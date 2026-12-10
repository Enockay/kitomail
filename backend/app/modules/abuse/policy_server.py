"""Postfix policy server for outbound limits (rules in limits.py).

Postfix sends one request per recipient as name=value lines ending with a blank line, and reads back
"action=...". Mail from outside (no sasl_username) and logins the platform does not manage, such as the
platform's own no-reply@ mailbox, are let through untouched. Postfix is set to carry on (DUNNO) when this
server is unreachable, so a platform redeploy never blocks anyone's mail.

Run: python -m app.modules.abuse.policy_server   (listens on 0.0.0.0:10040)
"""

import os
import socketserver
import threading
import time
from dataclasses import replace
from datetime import UTC, datetime

import redis
from sqlalchemy import select, update

from app.config import settings
from app.core.logging import configure_logging, log
from app.db.registry import import_all_models
from app.db.session import SyncSessionLocal
from app.modules.accounts.models import Account
from app.modules.billing.models import Plan
from app.modules.billing.periods import GOOD_STANDING
from app.modules.mailboxes.models import Mailbox
from app.modules.outbox.service import publish_sync

from . import events
from .limits import DEFAULT_DAILY, Decision, Sender, decide, paused_key, window_keys

CACHE_SECONDS = 60
_cache: dict[str, tuple[float, Sender | None]] = {}
_cache_lock = threading.Lock()
_redis = redis.Redis.from_url(settings.redis_url, decode_responses=True)


def lookup(login: str) -> Sender | None:
    """The mailbox behind a login, with its plan's daily limit. Cached for a minute."""
    now = time.monotonic()
    with _cache_lock:
        hit = _cache.get(login)
        if hit and now - hit[0] < CACHE_SECONDS:
            return hit[1]
    with SyncSessionLocal() as s:
        row = s.execute(
            select(Mailbox.id, Mailbox.account_id, Mailbox.address, Mailbox.sending_paused_at,
                   Plan.outbound_per_day_per_mailbox, Account.status)
            .join(Account, Account.id == Mailbox.account_id)
            .outerjoin(Plan, Plan.id == Account.plan_id)
            .where(Mailbox.address == login, Mailbox.deleted_at.is_(None))
        ).first()
    sender = None
    if row:
        sender = Sender(row.id, row.account_id, row.address, row.outbound_per_day_per_mailbox or DEFAULT_DAILY,
                        account_ok=row.status in GOOD_STANDING)
        if row.sending_paused_at is not None:
            _redis.set(paused_key(row.id), "1")   # heal the flag if Redis lost it
    with _cache_lock:
        _cache[login] = (now, sender)
    return sender


def pause(sender: Sender, hour_count: int) -> None:
    reason = f"Sent to {hour_count - 1} recipients in one hour (limit {sender.hourly_limit})."
    _redis.set(paused_key(sender.mailbox_id), "1")
    with SyncSessionLocal.begin() as s:
        result = s.execute(
            update(Mailbox).where(Mailbox.id == sender.mailbox_id, Mailbox.sending_paused_at.is_(None))
            .values(sending_paused_at=datetime.now(UTC), sending_paused_reason=reason)
        )
        changed = getattr(result, "rowcount", 0)
        if changed:
            publish_sync(s, events.SENDING_PAUSED, "mailbox", sender.mailbox_id,
                         {"mailbox_id": str(sender.mailbox_id), "reason": reason})
    log.warning("policy.paused", mailbox=sender.address, reason=reason)


def evaluate(attrs: dict[str, str]) -> str:
    login = attrs.get("sasl_username", "").strip().lower()
    if attrs.get("request") != "smtpd_access_policy" or not login or attrs.get("protocol_state") != "RCPT":
        return "DUNNO"
    sender = lookup(login)
    if sender is None:
        return "DUNNO"
    if _redis.exists(paused_key(sender.mailbox_id)):
        sender = replace(sender, paused=True)

    hour_key, day_key = window_keys(sender.mailbox_id, datetime.now(UTC))
    pipe = _redis.pipeline()
    pipe.incr(hour_key)
    pipe.expire(hour_key, 2 * 3600)
    pipe.incr(day_key)
    pipe.expire(day_key, 2 * 86400)
    hour_count, _, day_count, _ = pipe.execute()

    decision: Decision = decide(sender, login, attrs.get("sender", ""), hour_count, day_count)
    if not decision.count:
        undo = _redis.pipeline()
        undo.decr(hour_key)
        undo.decr(day_key)
        undo.execute()
    if decision.pause:
        pause(sender, hour_count)
    if decision.action != "DUNNO":
        log.info("policy.refused", mailbox=sender.address, recipient=attrs.get("recipient"),
                 action=decision.action[:3])
    return decision.action


class Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        attrs: dict[str, str] = {}
        for raw in self.rfile:
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if line:
                name, _, value = line.partition("=")
                attrs[name] = value
                continue
            try:
                action = evaluate(attrs)
            except Exception:   # never block mail because of our own bug or a database hiccup
                log.exception("policy.error")
                action = "DUNNO"
            self.wfile.write(f"action={action}\n\n".encode())
            self.wfile.flush()
            attrs = {}


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True


def main() -> None:
    configure_logging()
    import_all_models()
    port = int(os.environ.get("POLICY_PORT", "10040"))
    with Server(("0.0.0.0", port), Handler) as srv:  # noqa: S104  only reachable on the Docker networks
        log.info("policy.listening", port=port)
        srv.serve_forever()


if __name__ == "__main__":
    main()

