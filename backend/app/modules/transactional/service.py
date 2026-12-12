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

from app.config import settings
from app.core.errors import AppError, Conflict, Forbidden, NotFound, RateLimited, Unauthorized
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

from . import events, ips, templating, webhooks
from .models import ApiEvent, ApiKey, ApiMessage, ApiSuppression, ApiTemplate, ApiWebhook
from .pricing import get_pricing
from .schemas import (
    MAX_RECIPIENTS,
    MAX_SCHEDULE_HOURS,
    MAX_TOTAL_BYTES,
    SendEmail,
    TemplateIn,
    TemplateOut,
    TemplatePatch,
    TemplatePreview,
    TemplatePreviewIn,
)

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
    status_code, code = 402, "email_limit_reached"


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


def month_start(now: datetime) -> datetime:
    return day_start(now).replace(day=1)


def next_month(start: datetime) -> datetime:
    return (start.replace(day=28) + timedelta(days=4)).replace(day=1)


async def used_in_month(db: AsyncSession, account_id: uuid.UUID, start: datetime) -> int:
    """Recipients counted against the UTC calendar month starting at start. A scheduled email counts in the month
    it is due to go; failed and canceled ones do not count."""
    when = func.coalesce(ApiMessage.scheduled_at, ApiMessage.created_at)
    used = await db.scalar(select(func.coalesce(func.sum(ApiMessage.recipients), 0)).where(
        ApiMessage.account_id == account_id, when >= start, when < next_month(start),
        ApiMessage.status.not_in(("failed", "canceled"))))
    return int(used or 0)


def monthly_allowance(account: Account, plan: Plan) -> int:
    """Emails the plan includes each month, unless KitoMail staff set a different number for this account."""
    return account.api_monthly_limit if account.api_monthly_limit is not None else plan.api_emails_per_month


async def usage(db: AsyncSession, account: Account, plan: Plan) -> dict:
    start = month_start(utcnow())
    used, allowance = await used_in_month(db, account.id, start), monthly_allowance(account, plan)
    pricing = await get_pricing(db)
    return {"sent_this_month": used, "monthly_allowance": allowance, "included_left": max(0, allowance - used),
            "bought_emails": account.api_credits, "resets_at": next_month(start),
            "paused": account.api_paused_at is not None, "paused_reason": account.api_paused_reason,
            "price_per_1000_usd": pricing.price_per_1000_usd, "min_purchase_usd": pricing.min_usd,
            "max_purchase_usd": pricing.max_usd}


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
    subject, html, text, template_name = body.subject, body.html, body.text, None
    if body.template:
        if subject or html or text:
            raise AppError("Leave subject, html and text out when you send with a template: they come from it.",
                           {"field": "template"})
        tpl = await get_template(db, account_id, body.template)
        subject, html, text = templating.render(tpl.subject, tpl.html, tpl.text, body.variables)
        template_name = tpl.name
    elif not subject:
        raise AppError("subject: add a subject, or send with a template.", {"field": "subject"})
    scheduled_at = _schedule(body.send_at)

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
    if not html and not text:
        raise AppError("Send a body: html, text or both.", {"field": "html"})
    bad = [h for h in body.headers if h.lower() in RESERVED_HEADERS or not h.isascii() or ":" in h]
    if bad:
        raise AppError(f"These headers cannot be set: {', '.join(bad)}. Use the matching field instead.",
                       {"headers": bad})

    size = len((html or "").encode()) + len((text or "").encode())
    size += sum(_decoded_size(a.content, a.filename) for a in body.attachments)
    if size > MAX_TOTAL_BYTES:
        raise AppError("The email is larger than 10 MB with its attachments.", {"size_bytes": size})

    # Count against the month's allowance, then bought emails, under a per-account lock so parallel requests
    # cannot overshoot. The account row is locked too: the bought balance changes here and in workers.
    r = get_redis()
    async with r.lock(f"lock:apiquota:{account_id}", timeout=10, blocking_timeout=5):
        month = month_start(scheduled_at or utcnow())
        account = await db.scalar(select(Account).where(Account.id == account_id).with_for_update())
        assert account is not None
        used, allowance = await used_in_month(db, account_id, month), monthly_allowance(account, caller.plan)
        from_bought = max(0, recipients - max(0, allowance - used))
        if from_bought > account.api_credits:
            raise QuotaExceeded(
                f"You've used {used:,} of the {allowance:,} emails included this month"
                + (f" and have {account.api_credits:,} bought emails left" if account.api_credits else "")
                + f", and this email needs {recipients:,}. Buy more emails in the KitoMail dashboard "
                f"({settings.app_origin}/email-api), or wait until {next_month(month):%-d %B} when the "
                "included emails start again.",
                {"sent_this_month": used, "monthly_allowance": allowance, "bought_emails": account.api_credits,
                 "needed": recipients, "resets_at": next_month(month).isoformat(),
                 "buy_url": f"{settings.app_origin}/email-api"})
        account.api_credits -= from_bought
        msg = ApiMessage(account_id=account_id, api_key_id=caller.key.id, domain_id=domain.id,
                         from_email=from_email, from_name=from_name, to=to, cc=cc, bcc=bcc, reply_to=reply_to,
                         subject=subject, tags=[t[:64] for t in body.tags], recipients=recipients,
                         size_bytes=size, status="scheduled" if scheduled_at else "queued", attempts=0,
                         idempotency_key=idempotency_key, suppressed=sorted(blocked), scheduled_at=scheduled_at,
                         template=template_name, credits_used=from_bought,
                         content={"html": html, "text": text, "headers": body.headers,
                                  "attachments": [a.model_dump() for a in body.attachments]})
        db.add(msg)
        await db.flush()
    for address in sorted(blocked):
        db.add(ApiEvent(account_id=account_id, message_id=msg.id, recipient=address, type="suppressed",
                        detail="On your suppression list, so it was left out."))
    if scheduled_at is None:
        await publish(db, events.EMAIL_QUEUED, "api_message", msg.id, {"message_id": str(msg.id)})
    return msg


def _schedule(send_at: datetime | None) -> datetime | None:
    """send_at as a UTC time, or None to send now (also for times already past or under a minute away)."""
    if send_at is None:
        return None
    at = (send_at if send_at.tzinfo else send_at.replace(tzinfo=UTC)).astimezone(UTC)
    now = utcnow()
    if at > now + timedelta(hours=MAX_SCHEDULE_HOURS):
        raise AppError(f"send_at: at most {MAX_SCHEDULE_HOURS} hours ahead.", {"field": "send_at"})
    return at if at > now + timedelta(minutes=1) else None


async def cancel(db: AsyncSession, account_id: uuid.UUID, message_id: uuid.UUID, actor: Actor) -> ApiMessage:
    m = await db.scalar(select(ApiMessage).where(ApiMessage.id == message_id, ApiMessage.account_id == account_id)
                        .with_for_update())
    if m is None:
        raise NotFound("Email not found.")
    if m.status != "scheduled":
        raise Conflict(f"Only scheduled emails can be canceled, and this one is {m.status}.", {"status": m.status})
    m.status, m.content = "canceled", None
    if m.credits_used:
        account = await db.scalar(select(Account).where(Account.id == account_id).with_for_update())
        if account is not None:
            account.api_credits += m.credits_used
        m.credits_used = 0
    await record(db, actor, "api_email.cancel", "api_message", m.id, {"subject": m.subject})
    return m


# ---- Templates -----------------------------------------------------------------------------------------

MAX_TEMPLATES = 100


def template_out(t: ApiTemplate) -> TemplateOut:
    return TemplateOut.model_validate(t).model_copy(update={
        "variables": templating.used(t.subject, t.html, t.text),
        "required": templating.required(t.subject, t.html, t.text)})


async def list_templates(db: AsyncSession, account_id: uuid.UUID) -> list[ApiTemplate]:
    return list(await db.scalars(select(ApiTemplate).where(ApiTemplate.account_id == account_id)
                                 .order_by(ApiTemplate.name)))


async def get_template(db: AsyncSession, account_id: uuid.UUID, ref: str) -> ApiTemplate:
    """By name, or by id."""
    cond = ApiTemplate.name == ref.strip().lower()
    try:
        cond = cond | (ApiTemplate.id == uuid.UUID(ref))
    except ValueError:
        pass
    t = await db.scalar(select(ApiTemplate).where(ApiTemplate.account_id == account_id, cond))
    if t is None:
        raise NotFound(f"No template called {ref!r}. See your templates under Email API in the dashboard.",
                       {"template": ref})
    return t


async def _name_free(db: AsyncSession, account_id: uuid.UUID, name: str, but: uuid.UUID | None = None) -> None:
    cond = [ApiTemplate.account_id == account_id, ApiTemplate.name == name]
    if but is not None:
        cond.append(ApiTemplate.id != but)
    if await db.scalar(select(ApiTemplate.id).where(*cond)) is not None:
        raise Conflict(f"You already have a template called {name}.", {"field": "name"})


def _check_body(html: str | None, text: str | None) -> None:
    if not (html or "").strip() and not (text or "").strip():
        raise AppError("Add a body: html, text or both.", {"field": "html"})


async def create_template(db: AsyncSession, account_id: uuid.UUID, body: TemplateIn, actor: Actor) -> ApiTemplate:
    _check_body(body.html, body.text)
    count = await db.scalar(select(func.count()).select_from(ApiTemplate)
                            .where(ApiTemplate.account_id == account_id)) or 0
    if count >= MAX_TEMPLATES:
        raise AppError(f"At most {MAX_TEMPLATES} templates per account.")
    await _name_free(db, account_id, body.name)
    t = ApiTemplate(account_id=account_id, name=body.name, description=body.description, subject=body.subject,
                    html=body.html, text=body.text)
    db.add(t)
    await db.flush()
    await record(db, actor, "api_template.create", "api_template", t.id, {"name": t.name})
    return t


async def update_template(db: AsyncSession, account_id: uuid.UUID, ref: str, body: TemplatePatch,
                          actor: Actor) -> ApiTemplate:
    t = await get_template(db, account_id, ref)
    changes = body.model_dump(exclude_unset=True)
    if changes.get("name") is None:
        changes.pop("name", None)
    if changes.get("subject") is None:
        changes.pop("subject", None)
    if "name" in changes:
        await _name_free(db, account_id, changes["name"], but=t.id)
    _check_body(changes.get("html", t.html), changes.get("text", t.text))
    for k, v in changes.items():
        setattr(t, k, v)
    t.updated_at = utcnow()
    await db.flush()
    await record(db, actor, "api_template.update", "api_template", t.id, {"name": t.name, "fields": sorted(changes)})
    return t


async def delete_template(db: AsyncSession, account_id: uuid.UUID, ref: str, actor: Actor) -> None:
    t = await get_template(db, account_id, ref)
    await db.delete(t)
    await record(db, actor, "api_template.delete", "api_template", t.id, {"name": t.name})


def preview(body: TemplatePreviewIn) -> TemplatePreview:
    """Fills in what it can; missing required variables stay visible as {{ name }}."""
    v = body.variables
    return TemplatePreview(
        subject=templating.fill(body.subject, v, escape=False, strict=False) or "",
        html=templating.fill(body.html, v, escape=True, strict=False),
        text=templating.fill(body.text, v, escape=False, strict=False),
        variables=templating.used(body.subject, body.html, body.text),
        missing=templating.missing(v, body.subject, body.html, body.text))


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
