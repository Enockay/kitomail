"""What happened after our mail server took an API email: delivered, bounced, complained.

Runs in the bounce receiver and the worker, as the worker database role (no tenant scope; every row it writes
carries the account of the message it is about).
"""

import uuid
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.logging import log
from app.core.time import utcnow
from app.db.session import SyncSessionLocal
from app.modules.accounts.models import Account
from app.modules.outbox.service import publish_sync

from . import events
from .models import ApiEvent, ApiMessage, ApiSuppression
from .reports import Report, parse

# Pause an account's API sending when too much of its mail bounces or is reported as spam (last 7 days).
WINDOW = timedelta(days=7)
MIN_SAMPLE = 50              # recipients sent, before rates mean anything
MAX_BOUNCE_RATE = 0.10       # permanent (5.x.x) bounces
MAX_COMPLAINT_RATE = 0.005   # spam reports; providers start blocking around 0.3%
MIN_COMPLAINTS = 3

COUNTERS = {"delivered": "delivered", "bounced": "bounced", "complained": "complained"}


def ingest(raw: bytes, envelope_messages: list[uuid.UUID]) -> int:
    """A report that arrived for the bounce domain. Returns how many recipient events it recorded."""
    found = parse(raw)
    if not found:
        log.info("bounces.not_a_report", messages=[str(m) for m in envelope_messages])
        return 0
    recorded = 0
    with SyncSessionLocal.begin() as s:
        accounts: set[uuid.UUID] = set()
        for r in found:
            message_id = _which_message(r, envelope_messages)
            if message_id is None:
                continue
            account_id = record(s, message_id, r)
            if account_id:
                recorded += 1
                if r.type in ("bounced", "complained"):
                    accounts.add(account_id)
        for account_id in accounts:
            check_pause(s, account_id)
    return recorded


def _which_message(r: Report, envelope_messages: list[uuid.UUID]) -> uuid.UUID | None:
    """The signed bounce address is the proof a report is about our message. A report with no signed address
    (a spam complaint sent to fbl@) is matched by the Message-ID we generated, a random UUID."""
    if r.message_ref and (r.message_ref in envelope_messages or not envelope_messages):
        return r.message_ref
    return envelope_messages[0] if len(envelope_messages) == 1 else None


def record(s: Session, message_id: uuid.UUID, r: Report) -> uuid.UUID | None:
    """Stores one recipient's outcome once. Returns the account, or None if it was not ours or a repeat."""
    m = s.get(ApiMessage, message_id, with_for_update=True)
    if m is None:
        return None
    recipients = {a.lower() for a in m.to + m.cc + m.bcc}
    recipient = r.recipient
    if recipient not in recipients:
        if r.type == "complained" and len(recipients) == 1:
            recipient = next(iter(recipients))   # complaints often hide who complained
        else:
            log.warning("bounces.unknown_recipient", message_id=str(message_id), recipient=r.recipient)
            return None
    seen = s.scalar(select(ApiEvent.id).where(ApiEvent.message_id == m.id, ApiEvent.recipient == recipient,
                                               ApiEvent.type == r.type).limit(1))
    if seen is not None:
        return None
    event = ApiEvent(account_id=m.account_id, message_id=m.id, recipient=recipient, type=r.type,
                     status_code=r.status_code, detail=r.detail)
    s.add(event)
    if r.type in COUNTERS:
        setattr(m, COUNTERS[r.type], getattr(m, COUNTERS[r.type]) + 1)
    if r.hard or r.type == "complained":
        s.execute(insert(ApiSuppression).values(
            id=uuid.uuid4(), account_id=m.account_id, email=recipient,
            reason="complaint" if r.type == "complained" else "bounce",
            detail=r.detail or ("Marked as spam" if r.type == "complained" else None), message_id=m.id,
        ).on_conflict_do_nothing(index_elements=["account_id", "email"]))
    s.flush()
    if r.type != "deferred":
        notify(s, m, f"email.{r.type}", recipient=recipient, event_id=event.id)
    return m.account_id


def notify(s: Session, m: ApiMessage, type_: str, recipient: str | None = None,
           event_id: uuid.UUID | None = None) -> None:
    """Queue webhook deliveries for an event on one of the account's emails."""
    publish_sync(s, events.WEBHOOK_EVENT, "api_message", m.id, {
        "account_id": str(m.account_id), "message_id": str(m.id), "type": type_, "recipient": recipient,
        "event_id": str(event_id) if event_id else None, "at": utcnow().isoformat()})


def rates(s: Session, account_id: uuid.UUID) -> tuple[int, int, int]:
    """Recipients sent, permanent bounces and complaints over the last WINDOW."""
    since = utcnow() - WINDOW
    sent = s.scalar(select(func.coalesce(func.sum(ApiMessage.recipients), 0)).where(
        ApiMessage.account_id == account_id, ApiMessage.status == "sent", ApiMessage.sent_at >= since)) or 0
    rows = s.execute(
        select(ApiEvent.type, func.count()).where(
            ApiEvent.account_id == account_id, ApiEvent.created_at >= since,
            (ApiEvent.type == "complained") | ((ApiEvent.type == "bounced") & ApiEvent.status_code.like("5.%")))
        .group_by(ApiEvent.type)).all()
    counts: dict[str, int] = {row[0]: int(row[1]) for row in rows}
    return int(sent), counts.get("bounced", 0), counts.get("complained", 0)


def pause_reason(sent: int, bounced: int, complained: int) -> str | None:
    if sent < MIN_SAMPLE:
        return None
    if bounced / sent > MAX_BOUNCE_RATE:
        return (f"{bounced} of {sent} recipients ({bounced / sent:.0%}) bounced in the last 7 days. "
                "That usually means an old or bought list.")
    if complained >= MIN_COMPLAINTS and complained / sent > MAX_COMPLAINT_RATE:
        return f"{complained} recipients marked your email as spam in the last 7 days."
    return None


def check_pause(s: Session, account_id: uuid.UUID) -> None:
    account = s.get(Account, account_id, with_for_update=True)
    if account is None or account.api_paused_at is not None:
        return
    reason = pause_reason(*rates(s, account_id))
    if reason is None:
        return
    account.api_paused_at, account.api_paused_reason = utcnow(), reason[:300]
    publish_sync(s, events.SENDING_PAUSED, "account", account_id, {"account_id": str(account_id),
                                                                   "reason": reason})
    log.warning("api_email.paused", account_id=str(account_id), reason=reason)
