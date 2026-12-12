"""Admin console: the Email API across every account. Traffic and health, every email and key, and the controls
staff need: pause or resume an account's API sending, revoke a key, set an account's own daily limit."""

import uuid
from dataclasses import replace
from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import Date, Text, case, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy.sql.elements import ColumnElement, Label

from app.core.deps import DB, PlatformAdmin
from app.core.errors import AppError, NotFound
from app.core.time import utcnow
from app.modules.accounts.models import Account
from app.modules.admin.models import Setting
from app.modules.audit.service import Actor, record
from app.modules.auth.models import User
from app.modules.billing.models import Payment, Plan
from app.modules.outbox.service import publish
from app.modules.transactional import events
from app.modules.transactional import service as api
from app.modules.transactional.models import ApiEvent, ApiKey, ApiMessage
from app.modules.transactional.pricing import CURRENCY, SETTING_PRICE, get_pricing
from app.modules.transactional.schemas import EmailDetail, EmailOut, EventOut
from app.modules.transactional.tracking import MAX_BOUNCE_RATE, MAX_COMPLAINT_RATE

from . import service as admin_service

STUCK_AFTER = timedelta(minutes=15)


# ---- Shapes ---------------------------------------------------------------------------------------------

class DayPoint(BaseModel):
    day: date
    recipients: int
    delivered: int
    bounced: int
    complained: int


class AccountApi(BaseModel):
    account_id: uuid.UUID
    account_name: str
    plan_name: str | None
    sent_this_month: int
    monthly_allowance: int
    custom_limit: int | None = Field(description="Set by staff; null means the plan's monthly emails apply.")
    bought_emails: int
    recipients_7d: int
    delivered_7d: int
    bounced_7d: int
    complained_7d: int
    bounce_rate: float
    complaint_rate: float
    keys: int
    last_sent_at: datetime | None
    paused_at: datetime | None
    paused_reason: str | None


class ApiOverview(BaseModel):
    emails_today: int
    recipients_today: int
    queued: int
    scheduled: int
    stuck: int = Field(description="Queued for more than 15 minutes: the worker or mail server needs a look.")
    failed_24h: int
    recipients_7d: int
    delivered_7d: int
    bounced_7d: int
    complained_7d: int
    bounce_rate: float
    complaint_rate: float
    max_bounce_rate: float
    max_complaint_rate: float
    active_keys: int
    sending_accounts_7d: int
    paused_accounts: int
    daily: list[DayPoint]
    top: list[AccountApi]


class AdminEmail(EmailOut):
    account_name: str


class AdminEmailList(BaseModel):
    items: list[AdminEmail]
    total: int


class AdminEmailDetail(EmailDetail):
    account_name: str


class AdminKey(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    account_name: str
    name: str
    prefix: str
    allowed_ips: list[str]
    created_by_email: str | None
    last_used_at: datetime | None
    last_used_ip: str | None
    emails_7d: int
    recipients_7d: int
    emails_total: int
    created_at: datetime
    revoked_at: datetime | None


class PauseIn(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


class LimitIn(BaseModel):
    monthly_limit: int | None = Field(None, ge=0, le=10_000_000,
                                      description="Emails a month for this account; null to use the plan's.")


class CreditsIn(BaseModel):
    emails: int = Field(ge=-10_000_000, le=10_000_000, description="Emails to add; negative to take away.")
    note: str = Field(min_length=3, max_length=300)


class PricingOut(BaseModel):
    price_per_1000_usd: float
    min_purchase_usd: int
    max_purchase_usd: int
    emails_sold_30d: int
    revenue_30d_usd_cents: int


class PricingIn(BaseModel):
    price_per_1000_usd: float = Field(gt=0, le=1_000)


# ---- Queries --------------------------------------------------------------------------------------------

def _rate(part: int, whole: int) -> float:
    return round(part / whole, 4) if whole else 0.0


async def _accounts(db: AsyncSession, ids: list[uuid.UUID] | None = None, limit: int | None = None,
                    q: str | None = None) -> list[AccountApi]:
    """Accounts that use the API (a key or an email), busiest over the last 7 days first."""
    now = utcnow()
    since, month = now - timedelta(days=7), api.month_start(now)
    when = func.coalesce(ApiMessage.scheduled_at, ApiMessage.created_at)
    live = ApiMessage.status.not_in(("failed", "canceled"))
    def total(cond: ColumnElement[bool], col: InstrumentedAttribute[int], label: str) -> Label[int]:
        return func.coalesce(func.sum(case((cond, col))), 0).label(label)

    recent = ApiMessage.created_at >= since
    this_month = (when >= month) & (when < api.next_month(month)) & live
    stats = (select(ApiMessage.account_id.label("aid"),
                    total(recent, ApiMessage.recipients, "r7"), total(recent, ApiMessage.delivered, "d7"),
                    total(recent, ApiMessage.bounced, "b7"), total(recent, ApiMessage.complained, "c7"),
                    total(this_month, ApiMessage.recipients, "month"),
                    func.max(ApiMessage.sent_at).label("last"))
             .group_by(ApiMessage.account_id).subquery())
    keys = (select(ApiKey.account_id.label("aid"), func.count().label("n"))
            .where(ApiKey.revoked_at.is_(None)).group_by(ApiKey.account_id).subquery())
    stmt = (select(Account, Plan, stats, keys.c.n)
            .outerjoin(Plan, Plan.id == Account.plan_id)
            .outerjoin(stats, stats.c.aid == Account.id).outerjoin(keys, keys.c.aid == Account.id)
            .where(or_(stats.c.aid.is_not(None), keys.c.aid.is_not(None), Account.api_paused_at.is_not(None),
                       Account.api_monthly_limit.is_not(None), Account.api_credits > 0)))
    if ids is not None:
        stmt = stmt.where(Account.id.in_(ids))
    if q:
        stmt = stmt.where(Account.name.ilike(f"%{q.strip()}%"))
    stmt = stmt.order_by(func.coalesce(stats.c.r7, 0).desc(), Account.name)
    if limit:
        stmt = stmt.limit(limit)
    out = []
    for row in (await db.execute(stmt)).all():
        a, plan = row[0], row[1]
        r7, d7, b7, c7 = (int(row.r7 or 0), int(row.d7 or 0), int(row.b7 or 0), int(row.c7 or 0))
        out.append(AccountApi(
            account_id=a.id, account_name=a.name, plan_name=plan.name if plan else None,
            sent_this_month=int(row.month or 0),
            monthly_allowance=api.monthly_allowance(a, plan) if plan else (a.api_monthly_limit or 0),
            custom_limit=a.api_monthly_limit, bought_emails=a.api_credits,
            recipients_7d=r7, delivered_7d=d7, bounced_7d=b7, complained_7d=c7,
            bounce_rate=_rate(b7, r7), complaint_rate=_rate(c7, r7), keys=int(row.n or 0), last_sent_at=row.last,
            paused_at=a.api_paused_at, paused_reason=a.api_paused_reason))
    return out


async def overview(db: AsyncSession) -> ApiOverview:
    now = utcnow()
    today, since, since14 = api.day_start(now), now - timedelta(days=7), api.day_start(now) - timedelta(days=13)
    m = ApiMessage
    row = (await db.execute(select(
        func.count().filter(m.created_at >= today),
        func.coalesce(func.sum(m.recipients).filter(m.created_at >= today), 0),
        func.count().filter(m.status == "queued"),
        func.count().filter(m.status == "scheduled"),
        func.count().filter(m.status == "queued", func.coalesce(m.scheduled_at, m.created_at) < now - STUCK_AFTER),
        func.count().filter(m.status == "failed", m.created_at >= now - timedelta(days=1)),
        func.coalesce(func.sum(m.recipients).filter(m.created_at >= since), 0),
        func.coalesce(func.sum(m.delivered).filter(m.created_at >= since), 0),
        func.coalesce(func.sum(m.bounced).filter(m.created_at >= since), 0),
        func.coalesce(func.sum(m.complained).filter(m.created_at >= since), 0),
        func.count(func.distinct(m.account_id)).filter(m.created_at >= since),
    ))).one()
    day = cast(func.timezone("UTC", m.created_at), Date)
    daily_rows = {r[0]: r for r in (await db.execute(
        select(day, func.sum(m.recipients), func.sum(m.delivered), func.sum(m.bounced), func.sum(m.complained))
        .where(m.created_at >= since14).group_by(day))).all()}
    daily = []
    for i in range(14):
        d = (since14 + timedelta(days=i)).date()
        r = daily_rows.get(d)
        daily.append(DayPoint(day=d, recipients=int(r[1] or 0) if r else 0, delivered=int(r[2] or 0) if r else 0,
                              bounced=int(r[3] or 0) if r else 0, complained=int(r[4] or 0) if r else 0))
    active_keys = await db.scalar(select(func.count()).select_from(ApiKey).where(ApiKey.revoked_at.is_(None))) or 0
    paused = await db.scalar(select(func.count()).select_from(Account).where(Account.api_paused_at.is_not(None))) or 0
    r7, d7, b7, c7 = (int(row[6]), int(row[7]), int(row[8]), int(row[9]))
    return ApiOverview(
        emails_today=row[0], recipients_today=int(row[1]), queued=row[2], scheduled=row[3], stuck=row[4],
        failed_24h=row[5], recipients_7d=r7, delivered_7d=d7, bounced_7d=b7, complained_7d=c7,
        bounce_rate=_rate(b7, r7), complaint_rate=_rate(c7, r7), max_bounce_rate=MAX_BOUNCE_RATE,
        max_complaint_rate=MAX_COMPLAINT_RATE, active_keys=active_keys, sending_accounts_7d=row[10],
        paused_accounts=paused, daily=daily, top=await _accounts(db, limit=10))


async def messages(db: AsyncSession, account_id: uuid.UUID | None, status: str | None, q: str | None,
                   limit: int, offset: int) -> AdminEmailList:
    cond = []
    if account_id:
        cond.append(ApiMessage.account_id == account_id)
    if status:
        cond.append(ApiMessage.status == status)
    if q:
        like = f"%{q.strip()}%"
        cond.append(ApiMessage.subject.ilike(like) | ApiMessage.from_email.ilike(like)
                    | cast(ApiMessage.to, Text).ilike(like) | (cast(ApiMessage.id, Text) == q.strip()))
    total = await db.scalar(select(func.count()).select_from(ApiMessage).where(*cond)) or 0
    rows = (await db.execute(select(ApiMessage, Account.name).join(Account, Account.id == ApiMessage.account_id)
                             .where(*cond).order_by(ApiMessage.created_at.desc()).limit(limit).offset(offset))).all()
    return AdminEmailList(items=[AdminEmail(**EmailOut.model_validate(m).model_dump(), account_name=name)
                                 for m, name in rows], total=int(total))


async def message(db: AsyncSession, message_id: uuid.UUID) -> AdminEmailDetail:
    row = (await db.execute(select(ApiMessage, Account.name).join(Account, Account.id == ApiMessage.account_id)
                            .where(ApiMessage.id == message_id))).first()
    if row is None:
        raise NotFound("Email not found.")
    m, name = row
    evs = await db.scalars(select(ApiEvent).where(ApiEvent.message_id == m.id)
                           .order_by(ApiEvent.created_at, ApiEvent.recipient))
    return AdminEmailDetail(**EmailOut.model_validate(m).model_dump(), account_name=name,
                            events=[EventOut.model_validate(e) for e in evs])


async def keys(db: AsyncSession, account_id: uuid.UUID | None, include_revoked: bool) -> list[AdminKey]:
    """Every key with who made it, when and where it was last used, and how much it has sent."""
    since = utcnow() - timedelta(days=7)
    use = (select(ApiMessage.api_key_id.label("kid"), func.count().label("total"),
                  func.count().filter(ApiMessage.created_at >= since).label("e7"),
                  func.coalesce(func.sum(ApiMessage.recipients).filter(ApiMessage.created_at >= since), 0).label("r7"))
           .where(ApiMessage.api_key_id.is_not(None)).group_by(ApiMessage.api_key_id).subquery())
    stmt = (select(ApiKey, Account.name, User.email, use.c.total, use.c.e7, use.c.r7)
            .join(Account, Account.id == ApiKey.account_id)
            .outerjoin(User, User.id == ApiKey.created_by).outerjoin(use, use.c.kid == ApiKey.id))
    if account_id:
        stmt = stmt.where(ApiKey.account_id == account_id)
    if not include_revoked:
        stmt = stmt.where(ApiKey.revoked_at.is_(None))
    rows = (await db.execute(stmt.order_by(ApiKey.last_used_at.desc().nulls_last(), ApiKey.created_at.desc())
                             .limit(500))).all()
    return [AdminKey(id=k.id, account_id=k.account_id, account_name=name, name=k.name, prefix=k.prefix,
                     allowed_ips=list(k.allowed_ips or []), created_by_email=email, last_used_at=k.last_used_at,
                     last_used_ip=k.last_used_ip, emails_7d=int(e7 or 0), recipients_7d=int(r7 or 0),
                     emails_total=int(total or 0), created_at=k.created_at, revoked_at=k.revoked_at)
            for k, name, email, total, e7, r7 in rows]


async def _account(db: AsyncSession, account_id: uuid.UUID) -> Account:
    a = await db.get(Account, account_id)
    if a is None:
        raise NotFound("Account not found.")
    return a


async def revoke_key(db: AsyncSession, key_id: uuid.UUID, actor: Actor) -> None:
    key = await db.get(ApiKey, key_id)
    if key is None:
        raise NotFound("API key not found.")
    if key.revoked_at is None:
        key.revoked_at = utcnow()
        await record(db, replace(actor, account_id=key.account_id), "admin.api_key_revoke", "api_key", key.id,
                     {"name": key.name, "prefix": key.prefix})


async def pause(db: AsyncSession, account_id: uuid.UUID, reason: str, actor: Actor) -> None:
    a = await _account(db, account_id)
    if a.api_paused_at is not None:
        return
    a.api_paused_at, a.api_paused_reason = utcnow(), reason.strip()[:300]
    await publish(db, events.SENDING_PAUSED, "account", a.id, {"account_id": str(a.id), "reason": a.api_paused_reason})
    await record(db, actor, "admin.api_pause", "account", a.id, {"reason": a.api_paused_reason})


async def set_limit(db: AsyncSession, account_id: uuid.UUID, limit: int | None, actor: Actor) -> None:
    a = await _account(db, account_id)
    if a.api_monthly_limit == limit:
        return
    before, a.api_monthly_limit = a.api_monthly_limit, limit
    await record(db, actor, "admin.api_limit", "account", a.id, {"from": before, "to": limit})


async def add_credits(db: AsyncSession, account_id: uuid.UUID, emails: int, note: str, actor: Actor) -> None:
    """Give (or take back) bought emails by hand: a goodwill gift, or a payment taken outside Paystack."""
    a = await db.scalar(select(Account).where(Account.id == account_id).with_for_update())
    if a is None:
        raise NotFound("Account not found.")
    if a.api_credits + emails < 0:
        raise AppError(f"This account has only {a.api_credits:,} bought emails to take away.",
                       {"field": "emails", "bought_emails": a.api_credits})
    a.api_credits += emails
    await record(db, actor, "admin.api_credits", "account", a.id,
                 {"emails": emails, "balance": a.api_credits, "note": note.strip()})


async def pricing(db: AsyncSession) -> PricingOut:
    p = await get_pricing(db)
    since = utcnow() - timedelta(days=30)
    sold, revenue = (await db.execute(select(func.coalesce(func.sum(Payment.api_emails), 0),
                                             func.coalesce(func.sum(Payment.amount_cents), 0))
                                      .where(Payment.kind == "api_emails", Payment.status == "success",
                                             Payment.currency == CURRENCY, Payment.paid_at >= since))).one()
    return PricingOut(price_per_1000_usd=p.price_per_1000_usd, min_purchase_usd=p.min_usd,
                      max_purchase_usd=p.max_usd, emails_sold_30d=int(sold), revenue_30d_usd_cents=int(revenue))


async def set_pricing(db: AsyncSession, price: float, actor: Actor) -> PricingOut:
    before = (await get_pricing(db)).price_per_1000_usd
    setting = await db.get(Setting, SETTING_PRICE)
    if setting is None:
        db.add(Setting(key=SETTING_PRICE, value=price, updated_by=actor.id))
    else:
        setting.value, setting.updated_by, setting.updated_at = price, actor.id, utcnow()
    await record(db, actor, "admin.api_price", None, None, {"from": before, "to": price})
    await db.flush()
    return await pricing(db)


# ---- Routes ---------------------------------------------------------------------------------------------

router = APIRouter(prefix="/admin/email-api", tags=["admin"])


def _on(ctx: PlatformAdmin, request: Request, account_id: uuid.UUID) -> Actor:
    return replace(ctx.actor(request), account_id=account_id)


@router.get("/overview", response_model=ApiOverview)
async def get_overview(ctx: PlatformAdmin, db: DB) -> ApiOverview:
    return await overview(db)


@router.get("/accounts", response_model=list[AccountApi])
async def list_accounts(ctx: PlatformAdmin, db: DB,
                        q: Annotated[str | None, Query(max_length=120)] = None) -> list[AccountApi]:
    return await _accounts(db, q=q, limit=500)


@router.get("/messages", response_model=AdminEmailList)
async def list_messages(ctx: PlatformAdmin, db: DB, account_id: uuid.UUID | None = None, status: str | None = None,
                        q: Annotated[str | None, Query(max_length=120)] = None,
                        limit: Annotated[int, Query(ge=1, le=100)] = 50,
                        offset: Annotated[int, Query(ge=0)] = 0) -> AdminEmailList:
    return await messages(db, account_id, status, q, limit, offset)


@router.get("/messages/{message_id}", response_model=AdminEmailDetail)
async def get_message(message_id: uuid.UUID, ctx: PlatformAdmin, db: DB) -> AdminEmailDetail:
    return await message(db, message_id)


@router.get("/keys", response_model=list[AdminKey])
async def list_keys(ctx: PlatformAdmin, db: DB, account_id: uuid.UUID | None = None,
                    include_revoked: bool = False) -> list[AdminKey]:
    return await keys(db, account_id, include_revoked)


@router.post("/keys/{key_id}/revoke", status_code=204)
async def revoke(key_id: uuid.UUID, request: Request, ctx: PlatformAdmin, db: DB) -> Response:
    await revoke_key(db, key_id, ctx.actor(request))
    return Response(status_code=204)


@router.post("/accounts/{account_id}/pause", status_code=204)
async def pause_account(account_id: uuid.UUID, body: PauseIn, request: Request, ctx: PlatformAdmin,
                        db: DB) -> Response:
    await pause(db, account_id, body.reason, _on(ctx, request, account_id))
    return Response(status_code=204)


@router.post("/accounts/{account_id}/resume", status_code=204)
async def resume_account(account_id: uuid.UUID, request: Request, ctx: PlatformAdmin, db: DB) -> Response:
    await admin_service.resume_api(db, account_id, _on(ctx, request, account_id))
    return Response(status_code=204)


@router.put("/accounts/{account_id}/limit", status_code=204)
async def put_limit(account_id: uuid.UUID, body: LimitIn, request: Request, ctx: PlatformAdmin, db: DB) -> Response:
    await set_limit(db, account_id, body.monthly_limit, _on(ctx, request, account_id))
    return Response(status_code=204)


@router.post("/accounts/{account_id}/credits", status_code=204)
async def post_credits(account_id: uuid.UUID, body: CreditsIn, request: Request, ctx: PlatformAdmin,
                       db: DB) -> Response:
    await add_credits(db, account_id, body.emails, body.note, _on(ctx, request, account_id))
    return Response(status_code=204)


@router.get("/pricing", response_model=PricingOut)
async def get_pricing_route(ctx: PlatformAdmin, db: DB) -> PricingOut:
    return await pricing(db)


@router.put("/pricing", response_model=PricingOut)
async def put_pricing(body: PricingIn, request: Request, ctx: PlatformAdmin, db: DB) -> PricingOut:
    return await set_pricing(db, body.price_per_1000_usd, ctx.actor(request))
