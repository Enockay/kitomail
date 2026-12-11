"""Email API: keys, sending rules and logs. Workers deliver (app/workers/tasks/transactional.py)."""

import asyncio
import base64
import binascii
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parseaddr
from urllib.parse import urlsplit

import httpx
from sqlalchemy import Text, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, Forbidden, NotFound, RateLimited, Unauthorized
from app.core.rate_limit import get_redis
from app.core.security import hash_token, new_token, verify_password
from app.core.time import utcnow
from app.db.session import set_tenant
from app.modules.accounts.models import Account
from app.modules.audit.service import Actor, record
from app.modules.auth.models import User
from app.modules.billing.models import Plan
from app.modules.billing.periods import GOOD_STANDING
from app.modules.domains.models import Domain
from app.modules.outbox.service import publish

from . import events, ips, webhooks
from .models import ApiEvent, ApiKey, ApiMessage, ApiSuppression, ApiWebhook
from .schemas import MAX_RECIPIENTS, MAX_TOTAL_BYTES, SendEmail

KEY_PREFIX = "km_live_"
SENDABLE = ("active", "degraded")
PER_SECOND = 10          # requests per second per key
# A new account's API limit grows over its first weeks: protects the server's reputation from a bad sender.
# Headers we set ourselves, or that would let a message pass as something it is not.
RESERVED_HEADERS = {"from", "to", "cc", "bcc", "subject", "date", "message-id", "reply-to", "sender",
                    "return-path", "received", "dkim-signature", "content-type", "content-transfer-encoding",
                    "mime-version", "authentication-results", "arc-seal", "arc-message-signature",
                    "arc-authentication-results"}


class QuotaExceeded(AppError):
    status_code, code = 429, "daily_limit_reached"


class IpNotAllowed(AppError):
    status_code, code = 403, "ip_not_allowed"


class WrongPassword(AppError):
    status_code, code = 403, "wrong_password"


class SendingPaused(AppError):
    status_code, code = 403, "sending_paused"


class AllSuppressed(AppError):
    status_code, code = 422, "all_recipients_suppressed"


class InvalidSender(AppError):
    status_code, code = 403, "sender_not_allowed"


# ---- Keys ----------------------------------------------------------------------------------------------

async def confirm_password(user: User, password: str | None) -> None:
    """Creating a key, or opening it to more addresses, needs the account password again: a stolen session
    alone must not be enough to get a working key."""
    r = get_redis()
    bucket = f"rl:apikey-password:{user.id}"
    if int(await r.get(bucket) or 0) >= 5:
        raise RateLimited("Too many wrong passwords. Wait 15 minutes and try again.")
    if not password or not verify_password(user.password_hash, password):
        if await r.incr(bucket) == 1:
            await r.expire(bucket, 900)
        raise WrongPassword("That password is not right.")


async def create_key(db: AsyncSession, account_id: uuid.UUID, name: str, domain_id: uuid.UUID | None,
                     allowed_ips: list[str], actor: Actor) -> tuple[ApiKey, str]:
    if domain_id is not None:
        d = await db.scalar(select(Domain).where(Domain.id == domain_id, Domain.account_id == account_id,
                                                 Domain.deleted_at.is_(None)))
        if d is None:
            raise NotFound("Domain not found.")
    raw = KEY_PREFIX + new_token(24)
    key = ApiKey(account_id=account_id, name=name.strip(), prefix=raw[:len(KEY_PREFIX) + 4],
                 key_hash=hash_token(raw), domain_id=domain_id, allowed_ips=allowed_ips, created_by=actor.id)
    db.add(key)
    await db.flush()
    await record(db, actor, "api_key.create", "api_key", key.id, {"name": key.name, "allowed_ips": allowed_ips})
    await publish(db, events.KEY_ALERT, "api_key", key.id,
                  {"key_id": str(key.id), "action": "created", "by_user_id": str(actor.id)})
    return key, raw


async def update_key(db: AsyncSession, account_id: uuid.UUID, key_id: uuid.UUID, name: str | None,
                     allowed_ips: list[str] | None, actor: Actor) -> ApiKey:
    key = await db.scalar(select(ApiKey).where(ApiKey.id == key_id, ApiKey.account_id == account_id))
    if key is None or key.revoked_at is not None:
        raise NotFound("API key not found.")
    if name is not None:
        key.name = name.strip()
    if allowed_ips is not None and allowed_ips != key.allowed_ips:
        key.allowed_ips = allowed_ips
        await publish(db, events.KEY_ALERT, "api_key", key.id,
                      {"key_id": str(key.id), "action": "ips_changed", "by_user_id": str(actor.id)})
    await record(db, actor, "api_key.update", "api_key", key.id, {"name": key.name, "allowed_ips": key.allowed_ips})
    return key


async def list_keys(db: AsyncSession, account_id: uuid.UUID) -> list[ApiKey]:
    return list(await db.scalars(select(ApiKey).where(ApiKey.account_id == account_id)
                                 .order_by(ApiKey.revoked_at.is_not(None), ApiKey.created_at.desc())))


async def revoke_key(db: AsyncSession, account_id: uuid.UUID, key_id: uuid.UUID, actor: Actor) -> ApiKey:
    key = await db.scalar(select(ApiKey).where(ApiKey.id == key_id, ApiKey.account_id == account_id))
    if key is None:
        raise NotFound("API key not found.")
    if key.revoked_at is None:
        key.revoked_at = utcnow()
        await record(db, actor, "api_key.revoke", "api_key", key.id, {"name": key.name})
    return key


@dataclass(frozen=True)
class Caller:
    key: ApiKey
    account: Account
    plan: Plan

    def actor(self) -> Actor:
        return Actor(type="api_key", id=self.key.id, account_id=self.account.id)


async def authenticate(db: AsyncSession, authorization: str | None, ip: str | None) -> Caller:
    """Bearer km_live_... -> the key's account, with the transaction scoped to it (RLS applies)."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise Unauthorized("Send your API key as: Authorization: Bearer km_live_...")
    raw = authorization.split(" ", 1)[1].strip()
    invalid = Unauthorized("This API key is not valid or has been revoked.")
    if not raw.startswith(KEY_PREFIX):
        raise invalid
    key_hash = hash_token(raw)
    account_id = await db.scalar(select(func.api_key_account(key_hash)))
    if account_id is None:
        raise invalid
    await set_tenant(db, account_id)
    key = await db.scalar(select(ApiKey).where(ApiKey.key_hash == key_hash))
    account = await db.get(Account, account_id)
    if key is None or key.revoked_at is not None or account is None:
        raise invalid
    if not ips.allowed(ip, key.allowed_ips):
        raise IpNotAllowed(f"Requests from {ip or 'an unknown address'} may not use this key. Add the address to the "
                           "key's allowed IPs under Email API in the KitoMail dashboard.", {"ip": ip})
    if account.status not in GOOD_STANDING:
        raise Forbidden("This account cannot send right now. Check your plan in the KitoMail dashboard.",
                        {"account_status": account.status})
    plan = await db.scalar(select(Plan).where(Plan.id == account.plan_id))
    if plan is None:
        raise Forbidden("This account has no active plan.")
    await _throttle(key.id)
    if key.last_used_at is None or key.last_used_at < utcnow() - timedelta(minutes=5):
        key.last_used_at = utcnow()
    if key.last_used_ip != ip:
        key.last_used_ip = ip
    return Caller(key, account, plan)


async def _throttle(key_id: uuid.UUID) -> None:
    r = get_redis()
    bucket = f"rl:apikey:{key_id}:{int(datetime.now(UTC).timestamp())}"
    count = await r.incr(bucket)
    if count == 1:
        await r.expire(bucket, 2)
    if count > PER_SECOND:
        raise RateLimited(f"Too many requests: at most {PER_SECOND} per second per key.")


# ---- Limits --------------------------------------------------------------------------------------------

def day_start(now: datetime) -> datetime:
    return now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)


async def usage(db: AsyncSession, account: Account, plan: Plan) -> dict:
    now = utcnow()
    start = day_start(now)
    used = await db.scalar(select(func.coalesce(func.sum(ApiMessage.recipients), 0)).where(
        ApiMessage.account_id == account.id, ApiMessage.created_at >= start, ApiMessage.status != "failed")) or 0
    return {"sent_today": int(used), "daily_limit": plan.api_emails_per_day, "resets_at": start + timedelta(days=1),
            "paused": account.api_paused_at is not None, "paused_reason": account.api_paused_reason}


# ---- Sending -------------------------------------------------------------------------------------------

def _address(raw: str, field: str) -> tuple[str | None, str]:
    name, addr = parseaddr(raw)
    addr = addr.strip()
    local, _, domain = addr.rpartition("@")
    if not local or "." not in domain or " " in addr or len(addr) > 254:
        raise AppError(f"{field}: {raw!r} is not a valid email address.", {"field": field})
    return (name.strip() or None), addr.lower() if field != "from" else addr


def _decoded_size(b64: str, filename: str) -> int:
    try:
        return len(base64.b64decode(b64, validate=True))
    except (binascii.Error, ValueError):
        raise AppError(f"attachments: {filename!r} is not valid base64.", {"field": "attachments"}) from None


async def send(db: AsyncSession, caller: Caller, body: SendEmail, idempotency_key: str | None) -> ApiMessage:
    account_id = caller.account.id
    if idempotency_key:
        existing = await db.scalar(select(ApiMessage).where(ApiMessage.account_id == account_id,
                                                            ApiMessage.idempotency_key == idempotency_key))
        if existing is not None:
            return existing

    if caller.account.api_paused_at is not None:
        raise SendingPaused("Email API sending is paused for this account: "
                            f"{caller.account.api_paused_reason or 'too many bounces or complaints'} "
                            "Contact KitoMail support to turn it back on.")
    from_name, from_email = _address(body.from_, "from")
    domain_name = from_email.rsplit("@", 1)[1].lower()
    domain = await db.scalar(select(Domain).where(Domain.account_id == account_id, Domain.name == domain_name,
                                                  Domain.deleted_at.is_(None)))
    if domain is None:
        raise InvalidSender(f"{domain_name} is not one of your domains. Send from an address on a domain you "
                            "added to KitoMail.", {"domain": domain_name})
    if domain.status not in SENDABLE:
        raise InvalidSender(f"{domain_name} is not ready to send yet (status: {domain.status}). Finish its DNS "
                            "setup in the KitoMail dashboard.", {"domain": domain_name, "status": domain.status})
    if caller.key.domain_id is not None and caller.key.domain_id != domain.id:
        raise InvalidSender("This API key may only send from one domain, and this is not it.",
                            {"domain": domain_name})

    to = [_address(a, "to")[1] for a in body.to]
    cc = [_address(a, "cc")[1] for a in body.cc]
    bcc = [_address(a, "bcc")[1] for a in body.bcc]
    if not to:
        raise AppError("to: add at least one recipient.", {"field": "to"})
    if len(set(to + cc + bcc)) > MAX_RECIPIENTS:
        raise AppError(f"At most {MAX_RECIPIENTS} recipients per email across to, cc and bcc.",
                       {"recipients": len(set(to + cc + bcc))})
    blocked = await suppressed_among(db, account_id, to + cc + bcc)
    if blocked:
        to, cc, bcc = ([a for a in lst if a.lower() not in blocked] for lst in (to, cc, bcc))
        if not to + cc + bcc:
            raise AllSuppressed("Every recipient is on your suppression list (they bounced or reported spam "
                                "before), so nothing was sent.", {"suppressed": sorted(blocked)})
        if not to:   # keep a visible recipient: move the first cc/bcc up
            to = [(cc or bcc).pop(0)]
    recipients = len(set(to + cc + bcc))
    if recipients > MAX_RECIPIENTS:
        raise AppError(f"At most {MAX_RECIPIENTS} recipients per email across to, cc and bcc.",
                       {"recipients": recipients})
    reply_to = _address(body.reply_to, "reply_to")[1] if body.reply_to else None
    if not body.html and not body.text:
        raise AppError("Send a body: html, text or both.", {"field": "html"})
    bad = [h for h in body.headers if h.lower() in RESERVED_HEADERS or not h.isascii() or ":" in h]
    if bad:
        raise AppError(f"These headers cannot be set: {', '.join(bad)}. Use the matching field instead.",
                       {"headers": bad})

    size = len((body.html or "").encode()) + len((body.text or "").encode())
    size += sum(_decoded_size(a.content, a.filename) for a in body.attachments)
    if size > MAX_TOTAL_BYTES:
        raise AppError("The email is larger than 10 MB with its attachments.", {"size_bytes": size})

    # Count against today's limit under a per-account lock, so parallel requests cannot overshoot it.
    r = get_redis()
    async with r.lock(f"lock:apiquota:{account_id}", timeout=10, blocking_timeout=5):
        u = await usage(db, caller.account, caller.plan)
        if u["sent_today"] + recipients > u["daily_limit"]:
            raise QuotaExceeded(
                f"Daily limit reached: {u['sent_today']} of {u['daily_limit']} recipients used today. "
                "It resets at midnight UTC.", {"sent_today": u["sent_today"], "daily_limit": u["daily_limit"],
                                               "resets_at": u["resets_at"].isoformat()})
        msg = ApiMessage(account_id=account_id, api_key_id=caller.key.id, domain_id=domain.id,
                         from_email=from_email, from_name=from_name, to=to, cc=cc, bcc=bcc, reply_to=reply_to,
                         subject=body.subject, tags=[t[:64] for t in body.tags], recipients=recipients,
                         size_bytes=size, status="queued", attempts=0, idempotency_key=idempotency_key,
                         suppressed=sorted(blocked),
                         content={"html": body.html, "text": body.text, "headers": body.headers,
                                  "attachments": [a.model_dump() for a in body.attachments]})
        db.add(msg)
        await db.flush()
    for address in sorted(blocked):
        db.add(ApiEvent(account_id=account_id, message_id=msg.id, recipient=address, type="suppressed",
                        detail="On your suppression list, so it was left out."))
    await publish(db, events.EMAIL_QUEUED, "api_message", msg.id, {"message_id": str(msg.id)})
    return msg


# ---- Logs ----------------------------------------------------------------------------------------------

async def get_message(db: AsyncSession, account_id: uuid.UUID, message_id: uuid.UUID) -> ApiMessage:
    m = await db.scalar(select(ApiMessage).where(ApiMessage.id == message_id, ApiMessage.account_id == account_id))
    if m is None:
        raise NotFound("Email not found.")
    return m


async def list_messages(db: AsyncSession, account_id: uuid.UUID, status: str | None = None,
                        q: str | None = None, limit: int = 50, offset: int = 0) -> tuple[list[ApiMessage], int]:
    cond = [ApiMessage.account_id == account_id]
    if status:
        cond.append(ApiMessage.status == status)
    if q:
        like = f"%{q.strip()}%"
        cond.append(ApiMessage.subject.ilike(like) | ApiMessage.from_email.ilike(like)
                    | cast(ApiMessage.to, Text).ilike(like))
    total = await db.scalar(select(func.count()).select_from(ApiMessage).where(*cond)) or 0
    rows = await db.scalars(select(ApiMessage).where(*cond).order_by(ApiMessage.created_at.desc())
                            .limit(min(limit, 100)).offset(offset))
    return list(rows), int(total)


async def message_events(db: AsyncSession, account_id: uuid.UUID, message_id: uuid.UUID) -> list[ApiEvent]:
    return list(await db.scalars(select(ApiEvent).where(ApiEvent.account_id == account_id,
                                                        ApiEvent.message_id == message_id)
                                 .order_by(ApiEvent.created_at, ApiEvent.recipient)))


async def sending_domains(db: AsyncSession, account_id: uuid.UUID) -> list[Domain]:
    return list(await db.scalars(select(Domain).where(Domain.account_id == account_id,
                                                      Domain.deleted_at.is_(None)).order_by(Domain.name)))


# ---- Suppression list ----------------------------------------------------------------------------------

async def suppressed_among(db: AsyncSession, account_id: uuid.UUID, addresses: list[str]) -> set[str]:
    if not addresses:
        return set()
    rows = await db.scalars(select(ApiSuppression.email).where(
        ApiSuppression.account_id == account_id, ApiSuppression.email.in_([a.lower() for a in addresses])))
    return {str(e).lower() for e in rows}


async def list_suppressions(db: AsyncSession, account_id: uuid.UUID, q: str | None = None,
                            reason: str | None = None, limit: int = 50,
                            offset: int = 0) -> tuple[list[ApiSuppression], int]:
    cond = [ApiSuppression.account_id == account_id]
    if q:
        cond.append(ApiSuppression.email.ilike(f"%{q.strip()}%"))
    if reason:
        cond.append(ApiSuppression.reason == reason)
    total = await db.scalar(select(func.count()).select_from(ApiSuppression).where(*cond)) or 0
    rows = await db.scalars(select(ApiSuppression).where(*cond).order_by(ApiSuppression.created_at.desc())
                            .limit(min(limit, 100)).offset(offset))
    return list(rows), int(total)


async def add_suppression(db: AsyncSession, account_id: uuid.UUID, email: str, actor: Actor) -> ApiSuppression:
    address = _address(email, "email")[1]
    existing = await db.scalar(select(ApiSuppression).where(ApiSuppression.account_id == account_id,
                                                            ApiSuppression.email == address))
    if existing is not None:
        return existing
    row = ApiSuppression(account_id=account_id, email=address, reason="manual", detail="Added by you")
    db.add(row)
    await db.flush()
    await record(db, actor, "api_suppression.add", "api_suppression", row.id, {"email": address})
    return row


async def remove_suppression(db: AsyncSession, account_id: uuid.UUID, email: str, actor: Actor) -> None:
    row = await db.scalar(select(ApiSuppression).where(ApiSuppression.account_id == account_id,
                                                       ApiSuppression.email == email.strip().lower()))
    if row is None:
        raise NotFound("That address is not on your suppression list.")
    await db.delete(row)
    await record(db, actor, "api_suppression.remove", "api_suppression", row.id,
                 {"email": row.email, "reason": row.reason})


# ---- Webhooks ------------------------------------------------------------------------------------------

MAX_WEBHOOKS = 5


async def _checked_url(url: str) -> str:
    try:
        url = webhooks.check_url(url)
        parts = urlsplit(url)
        await asyncio.to_thread(webhooks.public_address, parts.hostname or "", parts.port or 443)
    except webhooks.UnsafeUrl as exc:
        raise AppError(str(exc), {"field": "url"}) from None
    return url


async def list_webhooks(db: AsyncSession, account_id: uuid.UUID) -> list[ApiWebhook]:
    return list(await db.scalars(select(ApiWebhook).where(ApiWebhook.account_id == account_id)
                                 .order_by(ApiWebhook.created_at)))


async def _webhook(db: AsyncSession, account_id: uuid.UUID, hook_id: uuid.UUID) -> ApiWebhook:
    hook = await db.scalar(select(ApiWebhook).where(ApiWebhook.id == hook_id, ApiWebhook.account_id == account_id))
    if hook is None:
        raise NotFound("Webhook not found.")
    return hook


async def create_webhook(db: AsyncSession, account_id: uuid.UUID, url: str, kinds: list[str],
                         actor: Actor) -> ApiWebhook:
    count = await db.scalar(select(func.count()).select_from(ApiWebhook).where(ApiWebhook.account_id == account_id))
    if (count or 0) >= MAX_WEBHOOKS:
        raise AppError(f"At most {MAX_WEBHOOKS} webhooks per account.")
    hook = ApiWebhook(account_id=account_id, url=await _checked_url(url), events=kinds,
                      secret=webhooks.new_secret(), active=True, failures=0)
    db.add(hook)
    await db.flush()
    await record(db, actor, "api_webhook.create", "api_webhook", hook.id, {"url": hook.url, "events": kinds})
    return hook


async def update_webhook(db: AsyncSession, account_id: uuid.UUID, hook_id: uuid.UUID, url: str | None,
                         kinds: list[str] | None, active: bool | None, actor: Actor) -> ApiWebhook:
    hook = await _webhook(db, account_id, hook_id)
    if url is not None and url.strip() != hook.url:
        hook.url = await _checked_url(url)
    if kinds is not None:
        hook.events = kinds
    if active is not None:
        hook.active = active
        if active:
            hook.failures = 0
    await record(db, actor, "api_webhook.update", "api_webhook", hook.id,
                 {"url": hook.url, "events": hook.events, "active": hook.active})
    return hook


async def delete_webhook(db: AsyncSession, account_id: uuid.UUID, hook_id: uuid.UUID, actor: Actor) -> None:
    hook = await _webhook(db, account_id, hook_id)
    await db.delete(hook)
    await record(db, actor, "api_webhook.delete", "api_webhook", hook.id, {"url": hook.url})


async def test_webhook(db: AsyncSession, account_id: uuid.UUID, hook_id: uuid.UUID) -> tuple[int | None, str | None]:
    """Sends a sample event now and reports what the endpoint said."""
    hook = await _webhook(db, account_id, hook_id)
    payload = {"id": str(uuid.uuid4()), "type": "webhook.test", "created_at": utcnow().isoformat(),
               "data": {"message": "A test from KitoMail. If you can read this, your endpoint works."}}
    try:
        code = await asyncio.to_thread(webhooks.post, hook.url, hook.secret, payload)
    except webhooks.UnsafeUrl as exc:
        return None, str(exc)
    except httpx.HTTPError as exc:
        return None, f"Could not reach your endpoint: {type(exc).__name__}: {exc}"[:300]
    return code, None if 200 <= code < 300 else f"Your endpoint answered HTTP {code}."
