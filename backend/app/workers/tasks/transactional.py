"""Delivers Email API messages: builds the MIME message and hands it to Postfix, which signs (rspamd DKIM)
and delivers it. Postfix's queue id is kept so delivery can be followed in its logs."""

import base64
import mimetypes
import re
import smtplib
import ssl
import uuid
from datetime import timedelta, timezone
from email.message import EmailMessage
from email.policy import SMTP
from email.utils import formataddr, formatdate
from pathlib import Path

import dkim
import httpx
from sqlalchemy import select

from app.config import settings
from app.core.logging import log
from app.core.time import utcnow
from app.db.session import SyncSessionLocal
from app.modules.accounts.models import Account
from app.modules.auth.models import User
from app.modules.billing.periods import GOOD_STANDING
from app.modules.domains.models import Domain
from app.modules.engine.dkim_keys import DkimKeyStore
from app.modules.notifications import templates
from app.modules.notifications.email import send_template
from app.modules.outbox.service import publish_sync
from app.modules.transactional import webhooks
from app.modules.transactional.events import EMAIL_QUEUED
from app.modules.transactional.models import ApiEvent, ApiKey, ApiMessage, ApiWebhook
from app.modules.transactional.reports import Report, bounce_address
from app.modules.transactional.tracking import check_pause, notify, record
from app.workers.celery_app import celery

MAX_ATTEMPTS = 6
DEFAULT_SELECTOR = "kito1"
_QUEUED_AS = re.compile(r"queued as ([0-9A-Za-z]+)")
_ENHANCED = re.compile(r"\b([245]\.\d{1,3}\.\d{1,3})\b")


class TemporaryFailure(Exception):
    """The mail server said try later (4xx) or could not be reached."""


def build_mime(m: ApiMessage) -> EmailMessage:
    content = m.content or {}
    msg = EmailMessage()
    msg["From"] = formataddr((m.from_name, m.from_email)) if m.from_name else m.from_email
    msg["To"] = ", ".join(m.to)
    if m.cc:
        msg["Cc"] = ", ".join(m.cc)
    if m.reply_to:
        msg["Reply-To"] = m.reply_to
    msg["Subject"] = m.subject
    msg["Date"] = formatdate(localtime=False)
    msg["Message-ID"] = f"<{m.id}@{m.from_email.rsplit('@', 1)[1]}>"
    for name, value in (content.get("headers") or {}).items():
        msg[name] = value.replace("\r", " ").replace("\n", " ")
    text, html = content.get("text"), content.get("html")
    if text:
        msg.set_content(text)
        if html:
            msg.add_alternative(html, subtype="html")
    else:
        msg.set_content(html or "", subtype="html")
    for a in content.get("attachments") or []:
        ctype = a.get("content_type") or mimetypes.guess_type(a["filename"])[0] or "application/octet-stream"
        maintype, _, subtype = ctype.partition("/")
        msg.add_attachment(base64.b64decode(a["content"]), maintype=maintype, subtype=subtype or "octet-stream",
                           filename=a["filename"])
    return msg


def _smtp() -> smtplib.SMTP:
    host = settings.api_smtp_host or settings.smtp_host
    port = settings.api_smtp_port or settings.smtp_port
    tls = settings.smtp_tls if settings.api_smtp_tls is None else settings.api_smtp_tls
    user = settings.api_smtp_user or settings.smtp_user
    password = settings.api_smtp_pass if settings.api_smtp_user else settings.smtp_pass
    ctx = ssl.create_default_context()
    server: smtplib.SMTP = (smtplib.SMTP_SSL(host, port, timeout=30, context=ctx) if tls
                            else smtplib.SMTP(host, port, timeout=30))
    if not tls and server.has_extn("starttls"):
        server.starttls(context=ctx)
    if user:
        server.login(user, password)
    return server


class Refused(ValueError):
    """Every recipient was refused; .refused says how."""
    def __init__(self, message: str, refused: list[tuple[str, int, str]]):
        super().__init__(message)
        self.refused = refused


def submit(msg: bytes, envelope_from: str, recipients: list[str],
           envid: str | None = None) -> tuple[str | None, list[tuple[str, int, str]]]:
    """Returns Postfix's queue id and the recipients it refused outright (address, code, reply).
    Raises TemporaryFailure (retry), Refused (nobody accepted) or ValueError (permanent)."""
    try:
        server = _smtp()
    except (OSError, smtplib.SMTPException) as exc:
        raise TemporaryFailure(f"Could not reach the mail server: {exc}") from exc
    with server:
        try:
            server.ehlo_or_helo_if_needed()
            # Ask for delivery status notifications: Postfix then reports back to the envelope sender when the
            # recipient's server accepts each recipient (or refuses it), which is how delivery is tracked.
            dsn = server.has_extn("dsn")
            mail_opts = ["RET=HDRS", f"ENVID={envid}"] if dsn and envid else []
            code, resp = server.mail(envelope_from, mail_opts)
            if code >= 400:
                raise (TemporaryFailure if code < 500 else ValueError)(
                    f"Sender refused: {code} {resp.decode(errors='replace')}")
            accepted = 0
            refused = []
            for rcpt in recipients:
                rcpt_opts = ["NOTIFY=SUCCESS,FAILURE", f"ORCPT=rfc822;{_xtext(rcpt)}"] if dsn else []
                code, resp = server.rcpt(rcpt, rcpt_opts)
                if code < 400:
                    accepted += 1
                elif code < 500:
                    raise TemporaryFailure(f"{rcpt} deferred: {code} {resp.decode(errors='replace')}")
                else:
                    refused.append((rcpt, code, resp.decode(errors="replace")))
            if not accepted:
                raise Refused("Every recipient was refused. " + "; ".join(f"{r}: {t}" for r, _, t in refused),
                              refused)
            code, resp = server.data(msg)
            if code >= 400:
                raise (TemporaryFailure if code < 500 else ValueError)(
                    f"Message refused: {code} {resp.decode(errors='replace')}")
        except (OSError, smtplib.SMTPServerDisconnected) as exc:
            raise TemporaryFailure(f"The mail server dropped the connection: {exc}") from exc
        match = _QUEUED_AS.search(resp.decode(errors="replace"))
        return (match.group(1) if match else None), refused


def _xtext(value: str) -> str:
    """RFC 3461 xtext: '+', '=' and anything outside printable ASCII as +XX."""
    return "".join(c if 33 <= ord(c) <= 126 and c not in "+=" else f"+{ord(c):02X}" for c in value)


SIGNED_HEADERS = [b"from", b"to", b"cc", b"reply-to", b"subject", b"date", b"message-id", b"mime-version",
                  b"content-type"]


def dkim_sign(raw: bytes, domain: str, selector: str) -> bytes | None:
    """Signs with the domain's own key. API mail is sent from our bounce domain, so rspamd (which signs only when
    the envelope and From domains match) leaves it to us. None when the domain has no key file."""
    key = DkimKeyStore(Path(settings.dkim_keys_dir)).read(domain, selector)
    if key is None:
        return None
    signature = dkim.sign(raw, selector.encode(), domain.encode(), key, include_headers=SIGNED_HEADERS,
                          canonicalize=(b"relaxed", b"relaxed"))
    return signature + raw


@celery.task(name="app.workers.tasks.transactional.deliver", bind=True, max_retries=MAX_ATTEMPTS)
def deliver(self, payload: dict) -> None:
    message_id = uuid.UUID(payload["message_id"])
    with SyncSessionLocal.begin() as s:
        m = s.get(ApiMessage, message_id)
        if m is None or m.status != "queued":
            return
        m.attempts += 1
        raw = build_mime(m).as_bytes(policy=SMTP)
        domain = s.get(Domain, m.domain_id)
        selector = (domain.dkim_selector if domain else None) or DEFAULT_SELECTOR
        recipients, from_email = list(dict.fromkeys(m.to + m.cc + m.bcc)), m.from_email
    sender_domain = from_email.rsplit("@", 1)[1].lower()
    signed = dkim_sign(raw, sender_domain, selector)
    if signed is not None:   # tracked: reports come back to the signed bounce address
        message, envelope, envid = signed, bounce_address(message_id), message_id.hex
    else:                    # no key here: send as before and let rspamd sign it; delivery is not tracked
        log.warning("api_email.unsigned", message_id=str(message_id), domain=sender_domain)
        message, envelope, envid = raw, from_email, None
    try:
        queue_id, refused = submit(message, envelope, recipients, envid=envid)
    except TemporaryFailure as exc:
        if self.request.retries >= MAX_ATTEMPTS:
            _finish(message_id, "failed", error=f"Gave up after {MAX_ATTEMPTS + 1} tries: {exc}")
            return
        log.warning("api_email.retry", message_id=str(message_id), error=str(exc))
        raise self.retry(countdown=min(30 * 2 ** self.request.retries, 1800)) from exc
    except Refused as exc:
        _finish(message_id, "failed", error=str(exc)[:1000], refused=exc.refused)
        return
    except ValueError as exc:
        _finish(message_id, "failed", error=str(exc)[:1000])
        return
    _finish(message_id, "sent", queue_id=queue_id, refused=refused)


def _finish(message_id: uuid.UUID, status: str, error: str | None = None, queue_id: str | None = None,
            refused: list[tuple[str, int, str]] | None = None) -> None:
    with SyncSessionLocal.begin() as s:
        m = s.get(ApiMessage, message_id)
        if m is None:
            return
        # Recipients our mail server turned down on the spot count as bounces, like ones refused later.
        for rcpt, code, reply in refused or []:
            enhanced = _ENHANCED.search(reply)
            status_code = enhanced.group(1) if enhanced else f"{code // 100}.0.0"
            record(s, m.id, Report("bounced", rcpt.lower(), status_code, f"{code} {reply}"[:1000]))
        if refused:
            check_pause(s, m.account_id)
        m.status, m.error, m.queue_id = status, error, queue_id
        if status == "failed":
            refund_credits(s, m)
        m.content = None   # the body is not kept once the mail server has it (or it failed for good)
        if status == "sent":
            m.sent_at = utcnow()
        notify(s, m, f"email.{status}")


def refund_credits(s, m: ApiMessage) -> None:
    """Give back the bought emails a message took, once it is clear it will never go."""
    if m.credits_used:
        account = s.get(Account, m.account_id, with_for_update=True)
        if account is not None:
            account.api_credits += m.credits_used
        m.credits_used = 0


@celery.task(name="app.workers.tasks.transactional.dispatch_scheduled")
def dispatch_scheduled() -> int:
    """Hands scheduled emails whose time has come to deliver(). Rows are locked and skipped if locked, so a
    cancel in flight and a second beat cannot both act on one email."""
    with SyncSessionLocal.begin() as s:
        due = s.scalars(select(ApiMessage).where(ApiMessage.status == "scheduled",
                                                 ApiMessage.scheduled_at <= utcnow())
                        .order_by(ApiMessage.scheduled_at).limit(500).with_for_update(skip_locked=True)).all()
        accounts: dict[uuid.UUID, Account | None] = {}
        for m in due:
            if m.account_id not in accounts:
                accounts[m.account_id] = s.get(Account, m.account_id)
            account = accounts[m.account_id]
            if account is None or account.api_paused_at is not None or account.status not in GOOD_STANDING:
                why = ("Email API sending was paused for this account" if account and account.api_paused_at
                       else "This account could not send")
                m.status, m.error, m.content = "failed", f"Not sent: {why} when it was due.", None
                refund_credits(s, m)
                notify(s, m, "email.failed")
                continue
            m.status = "queued"
            publish_sync(s, EMAIL_QUEUED, "api_message", m.id, {"message_id": str(m.id)})
        return len(due)


EAT = timezone(timedelta(hours=3), "EAT")


@celery.task(name="app.workers.tasks.transactional.key_alert", autoretry_for=(OSError,), retry_backoff=30,
             max_retries=5)
def key_alert(payload: dict) -> None:
    """Tell the account owner, and whoever made the change, that a key was created or opened to new addresses."""
    with SyncSessionLocal() as s:
        key = s.get(ApiKey, uuid.UUID(payload["key_id"]))
        account = s.get(Account, key.account_id) if key else None
        if key is None or account is None:
            return
        by = s.get(User, uuid.UUID(payload["by_user_id"])) if payload.get("by_user_id") else None
        owner = s.get(User, account.owner_user_id)
        people = {u.email.lower(): u for u in (by, owner) if u is not None}
        when = (key.created_at if payload["action"] == "created" else utcnow()).astimezone(EAT)
        details = (account.name, payload["action"], key.name, by.email if by else "Someone",
                   when.strftime("%d %b %Y, %H:%M EAT"), list(key.allowed_ips))
        recipients = [(u.email, u.full_name) for u in people.values()]
    for to, full_name in recipients:
        send_template(to, templates.api_key_alert(full_name, *details, f"{settings.app_origin}/email-api"))


# ---- Webhooks ------------------------------------------------------------------------------------------

WEBHOOK_TRIES = 8          # about 4 hours of retries
DISABLE_AFTER = 100        # failures in a row before an endpoint is switched off


def webhook_payload(m: ApiMessage, event: dict, e: ApiEvent | None) -> dict:
    data = {"email_id": str(m.id), "from": m.from_email, "to": m.to, "cc": m.cc, "subject": m.subject,
            "tags": m.tags, "template": m.template, "recipient": event.get("recipient")}
    if e is not None:
        data.update(status_code=e.status_code, detail=e.detail)
    if event["type"] == "email.failed":
        data["error"] = m.error
    ident = event.get("event_id") or str(uuid.uuid5(m.id, event["type"]))
    return {"id": ident, "type": event["type"], "created_at": event.get("at"), "data": data}


@celery.task(name="app.workers.tasks.transactional.webhook_fanout")
def webhook_fanout(event: dict) -> None:
    """One email event -> one signed POST per endpoint of the account that wants it."""
    with SyncSessionLocal() as s:
        m = s.get(ApiMessage, uuid.UUID(event["message_id"]))
        if m is None:
            return
        hooks = s.scalars(select(ApiWebhook.id).where(ApiWebhook.account_id == m.account_id,
                                                      ApiWebhook.active.is_(True),
                                                      ApiWebhook.events.any(event["type"]))).all()
        if not hooks:
            return
        e = s.get(ApiEvent, uuid.UUID(event["event_id"])) if event.get("event_id") else None
        payload = webhook_payload(m, event, e)
    for hook_id in hooks:
        webhook_post.delay(str(hook_id), payload)


@celery.task(name="app.workers.tasks.transactional.webhook_post", bind=True, max_retries=WEBHOOK_TRIES)
def webhook_post(self, hook_id: str, payload: dict) -> None:
    with SyncSessionLocal() as s:
        hook = s.get(ApiWebhook, uuid.UUID(hook_id))
        if hook is None or not hook.active:
            return
        url, secret = hook.url, hook.secret
    error = None
    try:
        code = webhooks.post(url, secret, payload)
        if not 200 <= code < 300:
            error = f"Your endpoint answered HTTP {code}."
    except webhooks.UnsafeUrl as exc:
        _webhook_result(hook_id, str(exc))
        return                                   # retrying will not help
    except httpx.HTTPError as exc:
        error = f"Could not reach your endpoint: {type(exc).__name__}: {exc}"[:500]
    _webhook_result(hook_id, error)
    if error and self.request.retries < WEBHOOK_TRIES:
        raise self.retry(countdown=min(60 * 2 ** self.request.retries, 3600))


def _webhook_result(hook_id: str, error: str | None) -> None:
    with SyncSessionLocal.begin() as s:
        hook = s.get(ApiWebhook, uuid.UUID(hook_id), with_for_update=True)
        if hook is None:
            return
        if error is None:
            hook.last_success_at, hook.failures = utcnow(), 0
            return
        hook.last_error, hook.last_error_at, hook.failures = error, utcnow(), hook.failures + 1
        if hook.failures >= DISABLE_AFTER:
            hook.active = False
            log.warning("webhook.disabled", hook_id=hook_id, error=error)


# ---- Pausing -------------------------------------------------------------------------------------------

@celery.task(name="app.workers.tasks.transactional.paused_notice", autoretry_for=(OSError,), retry_backoff=30,
             max_retries=5)
def paused_notice(payload: dict) -> None:
    with SyncSessionLocal() as s:
        account = s.get(Account, uuid.UUID(payload["account_id"]))
        owner = s.get(User, account.owner_user_id) if account else None
        if account is None or owner is None or account.api_paused_at is None:
            return
        to, full_name, name = owner.email, owner.full_name, account.name
    send_template(to, templates.api_sending_paused(full_name, name, payload.get("reason", ""),
                                                   f"{settings.app_origin}/email-api"))
