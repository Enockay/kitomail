"""Platform admin: every account, plan, payment and paused mailbox across tenants.

Runs in a session where the caller is a verified platform admin and the platform_admin RLS policy is on
(see core.deps.platform_admin). Every change is written to the audit log with the admin as actor.
"""

import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFound
from app.core.ids import uuid7
from app.core.time import utcnow
from app.modules.abuse import service as abuse
from app.modules.accounts.models import Account, Membership
from app.modules.audit.models import AuditLog
from app.modules.audit.service import Actor, record
from app.modules.auth.models import User
from app.modules.billing import events as billing_events
from app.modules.billing.models import Payment, Plan, Subscription
from app.modules.billing.periods import REMIND_BEFORE
from app.modules.domains.models import Domain
from app.modules.mailboxes.models import Mailbox
from app.modules.outbox.service import publish

from . import schemas as s
from .models import Setting
from .rules import SETTING_SHOW_PRICES, granted_period, granted_status, restored_status


def _month_start(d: datetime) -> datetime:
    return d.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


async def overview(db: AsyncSession) -> s.AdminOverview:
    now = utcnow()
    this_month = _month_start(now)
    last_month = _month_start(this_month - timedelta(days=1))
    by_status: dict[str, int] = {st: n for st, n in (await db.execute(
        select(Account.status, func.count()).group_by(Account.status))).all()}

    async def revenue(start: datetime, end: datetime) -> int:
        return int(await db.scalar(select(func.coalesce(func.sum(Payment.amount_cents), 0)).where(
            Payment.status == "success", Payment.paid_at >= start, Payment.paid_at < end)) or 0)

    paid_until = (select(Subscription.account_id, func.max(Subscription.period_end).label("end"))
                  .group_by(Subscription.account_id).subquery())
    return s.AdminOverview(
        accounts_total=sum(by_status.values()),
        accounts_by_status=by_status,
        signups_last_7_days=await db.scalar(select(func.count()).select_from(Account)
                                            .where(Account.created_at >= now - timedelta(days=7))) or 0,
        domains_active=await db.scalar(select(func.count()).select_from(Domain).where(
            Domain.deleted_at.is_(None), Domain.status.in_(("active", "degraded")))) or 0,
        mailboxes_total=await db.scalar(select(func.count()).select_from(Mailbox)
                                        .where(Mailbox.deleted_at.is_(None))) or 0,
        revenue_this_month_cents=await revenue(this_month, now + timedelta(days=1)),
        revenue_last_month_cents=await revenue(last_month, this_month),
        payments_pending=await db.scalar(select(func.count()).select_from(Payment).where(
            Payment.status == "pending", Payment.created_at > now - timedelta(days=2))) or 0,
        mailboxes_paused=await db.scalar(select(func.count()).select_from(Mailbox).where(
            Mailbox.sending_paused_at.is_not(None), Mailbox.deleted_at.is_(None))) or 0,
        trials_ending_soon=await db.scalar(
            select(func.count()).select_from(Account).join(paid_until, paid_until.c.account_id == Account.id)
            .where(Account.status == "trial", paid_until.c.end > now, paid_until.c.end <= now + REMIND_BEFORE)) or 0,
    )


def _account_rows():
    paid_until = (select(func.max(Subscription.period_end)).where(Subscription.account_id == Account.id)
                  .correlate(Account).scalar_subquery())
    domains = (select(func.count()).select_from(Domain)
               .where(Domain.account_id == Account.id, Domain.deleted_at.is_(None))
               .correlate(Account).scalar_subquery())
    mailboxes = (select(func.count()).select_from(Mailbox)
                 .where(Mailbox.account_id == Account.id, Mailbox.deleted_at.is_(None))
                 .correlate(Account).scalar_subquery())
    return (select(Account, User.email, User.full_name, Plan.code, Plan.name,
                   paid_until.label("paid_until"), domains.label("domains"), mailboxes.label("mailboxes"))
            .join(User, User.id == Account.owner_user_id)
            .outerjoin(Plan, Plan.id == Account.plan_id))


def _row(r: Any) -> s.AdminAccountRow:
    a, email, full_name, code, plan_name, paid_until, domains, mailboxes = r
    return s.AdminAccountRow(id=a.id, name=a.name, owner_email=email, owner_name=full_name, status=a.status,
                             plan_code=code, plan_name=plan_name, paid_until=paid_until,
                             domains=domains or 0, mailboxes=mailboxes or 0, created_at=a.created_at)


async def list_accounts(db: AsyncSession, q: str | None, status: str | None,
                        limit: int, offset: int) -> s.AdminAccountList:
    query = _account_rows()
    if q:
        like = f"%{q.strip()}%"
        has_domain = (select(Domain.id).where(Domain.account_id == Account.id, Domain.name.ilike(like))
                      .correlate(Account).exists())
        query = query.where(or_(Account.name.ilike(like), User.email.ilike(like), has_domain))
    if status:
        query = query.where(Account.status == status)
    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = (await db.execute(query.order_by(Account.created_at.desc()).limit(limit).offset(offset))).all()
    return s.AdminAccountList(items=[_row(r) for r in rows], total=total)


async def _account_row(db: AsyncSession, account_id: uuid.UUID) -> s.AdminAccountRow:
    r = (await db.execute(_account_rows().where(Account.id == account_id))).first()
    if r is None:
        raise NotFound("Account not found.")
    return _row(r)


def _payment(p: Payment, plan_name: str, account_name: str) -> s.AdminPayment:
    return s.AdminPayment(id=p.id, account_id=p.account_id, account_name=account_name, reference=p.reference,
                          plan_name=plan_name, months=p.months, amount_cents=p.amount_cents, currency=p.currency,
                          provider=p.provider, status=p.status, channel=p.channel, paid_at=p.paid_at,
                          period_end=p.period_end, error=p.error, created_at=p.created_at)


async def account_detail(db: AsyncSession, account_id: uuid.UUID) -> s.AdminAccountDetail:
    row = await _account_row(db, account_id)
    members = (await db.execute(select(Membership.role, User).join(User, User.id == Membership.user_id)
                                .where(Membership.account_id == account_id).order_by(Membership.created_at))).all()
    domains = (await db.scalars(select(Domain).where(Domain.account_id == account_id, Domain.deleted_at.is_(None))
                                .order_by(Domain.created_at))).all()
    mailboxes = (await db.scalars(select(Mailbox).where(Mailbox.account_id == account_id,
                                                        Mailbox.deleted_at.is_(None)).order_by(Mailbox.address))).all()
    subs = (await db.execute(select(Subscription, Plan.name).join(Plan, Plan.id == Subscription.plan_id)
                             .where(Subscription.account_id == account_id)
                             .order_by(Subscription.period_end.desc()).limit(20))).all()
    pays = (await db.execute(select(Payment, Plan.name).join(Plan, Plan.id == Payment.plan_id)
                             .where(Payment.account_id == account_id)
                             .order_by(Payment.created_at.desc()).limit(50))).all()
    return s.AdminAccountDetail(
        account=row,
        members=[s.AdminMember(user_id=u.id, email=u.email, full_name=u.full_name, role=role,
                               last_login_at=u.last_login_at) for role, u in members],
        domains=[s.AdminDomain(id=d.id, name=d.name, status=d.status, health=d.health, created_at=d.created_at)
                 for d in domains],
        mailboxes=[s.AdminMailbox(id=m.id, address=m.address, status=m.status, used_mb=m.used_mb, quota_mb=m.quota_mb,
                                  sending_paused_at=m.sending_paused_at, sending_paused_reason=m.sending_paused_reason)
                   for m in mailboxes],
        subscriptions=[s.AdminSubscription(plan_name=name, status=sub.status, provider=sub.provider,
                                           period_start=sub.period_start, period_end=sub.period_end)
                       for sub, name in subs],
        payments=[_payment(p, name, row.name) for p, name in pays],
    )


async def _lock_account(db: AsyncSession, account_id: uuid.UUID) -> Account:
    account = await db.get(Account, account_id, with_for_update=True)
    if account is None:
        raise NotFound("Account not found.")
    return account


async def _plan(db: AsyncSession, code: str) -> Plan:
    plan = await db.scalar(select(Plan).where(Plan.code == code))
    if plan is None:
        raise AppError(f"No plan with code '{code}'.", {"field": "plan_code"})
    return plan


async def add_time(db: AsyncSession, account_id: uuid.UUID, body: s.AddTimeIn, actor: Actor) -> s.AdminAccountDetail:
    """Give an account paid time by hand: a bank or cash payment, or time on the house."""
    account = await _lock_account(db, account_id)
    plan = await _plan(db, body.plan_code)
    now = utcnow()
    current_end = await db.scalar(select(func.max(Subscription.period_end))
                                  .where(Subscription.account_id == account_id))
    start, end = granted_period(now, current_end, body.months, body.days)
    is_trial = plan.code == "trial"
    db.add(Subscription(account_id=account_id, plan_id=plan.id, status="trialing" if is_trial else "active",
                        period_start=start, period_end=end, provider="manual"))
    account.plan_id = plan.id
    if is_trial and account.status != "suspended":
        account.status = "trial"
    else:
        account.status = granted_status(account.status)
    amount_cents = round(body.amount_kes * 100)
    if body.months >= 1:
        db.add(Payment(account_id=account_id, plan_id=plan.id, months=body.months, amount_cents=amount_cents,
                       currency="KES", provider="manual", reference=f"man_{uuid7().hex[:24]}", status="success",
                       channel=body.channel, paid_at=now, period_end=end, created_by=actor.id))
    await record(db, actor, "admin.add_time", "account", account_id,
                 {"plan": plan.code, "months": body.months, "days": body.days, "amount_cents": amount_cents,
                  "channel": body.channel, "note": body.note, "until": end.isoformat()})
    await db.flush()
    return await account_detail(db, account_id)


async def change_plan(db: AsyncSession, account_id: uuid.UUID, code: str, actor: Actor) -> s.AdminAccountDetail:
    account = await _lock_account(db, account_id)
    plan = await _plan(db, code)
    old = await db.get(Plan, account.plan_id) if account.plan_id else None
    account.plan_id = plan.id
    await record(db, actor, "admin.change_plan", "account", account_id,
                 {"from": old.code if old else None, "to": plan.code})
    await db.flush()
    return await account_detail(db, account_id)


async def suspend(db: AsyncSession, account_id: uuid.UUID, reason: str, actor: Actor) -> s.AdminAccountDetail:
    account = await _lock_account(db, account_id)
    if account.status == "suspended":
        raise AppError("This account is already suspended.")
    was, account.status = account.status, "suspended"
    await record(db, actor, "admin.suspend", "account", account_id, {"reason": reason, "was": was})
    await db.flush()
    return await account_detail(db, account_id)


async def restore(db: AsyncSession, account_id: uuid.UUID, actor: Actor) -> s.AdminAccountDetail:
    account = await _lock_account(db, account_id)
    if account.status != "suspended":
        raise AppError("This account is not suspended.")
    latest = (await db.execute(select(Subscription.status, Subscription.period_end)
                               .where(Subscription.account_id == account_id)
                               .order_by(Subscription.period_end.desc()).limit(1))).first()
    account.status = restored_status(latest[0] if latest else None, latest[1] if latest else None, utcnow())
    await record(db, actor, "admin.restore", "account", account_id, {"now": account.status})
    await db.flush()
    return await account_detail(db, account_id)


# --- Plans and prices ----------------------------------------------------------------------------------

async def _show_prices(db: AsyncSession) -> bool:
    setting = await db.get(Setting, SETTING_SHOW_PRICES)
    return bool(setting.value) if setting else False


async def plans(db: AsyncSession) -> s.PlansOut:
    counts: dict[uuid.UUID | None, int] = {pid: n for pid, n in (await db.execute(
        select(Account.plan_id, func.count()).group_by(Account.plan_id))).all()}
    rows = (await db.scalars(select(Plan).order_by(Plan.sort_order))).all()
    return s.PlansOut(show_prices=await _show_prices(db), plans=[
        s.AdminPlan(id=p.id, code=p.code, name=p.name, price_kes_cents=p.price_kes_cents,
                    price_usd_cents=p.price_usd_cents,
                    max_domains=p.max_domains, max_mailboxes=p.max_mailboxes, max_aliases=p.max_aliases,
                    storage_mb_per_mailbox=p.storage_mb_per_mailbox,
                    outbound_per_day_per_mailbox=p.outbound_per_day_per_mailbox, is_active=p.is_active,
                    sort_order=p.sort_order, accounts=counts.get(p.id, 0)) for p in rows])


async def update_plan(db: AsyncSession, code: str, patch: s.PlanPatch, actor: Actor) -> s.PlansOut:
    plan = await _plan(db, code)
    changes: dict[str, Any] = {}
    data = patch.model_dump(exclude_unset=True)
    if "price_kes" in data:
        if plan.code == "trial" and data["price_kes"]:
            raise AppError("The trial is free and cannot have a price.", {"field": "price_kes"})
        data["price_kes_cents"] = round(data.pop("price_kes") * 100)
    if "price_usd" in data:
        if plan.code == "trial" and data["price_usd"]:
            raise AppError("The trial is free and cannot have a price.", {"field": "price_usd"})
        data["price_usd_cents"] = round(data.pop("price_usd") * 100)
    for field, value in data.items():
        if value is not None and getattr(plan, field) != value:
            changes[field] = [getattr(plan, field), value]
            setattr(plan, field, value)
    if changes:
        await record(db, actor, "admin.update_plan", "plan", plan.id, {"plan": plan.code, "changes": changes})
    await db.flush()
    return await plans(db)


async def set_show_prices(db: AsyncSession, show: bool, actor: Actor) -> s.PlansOut:
    setting = await db.get(Setting, SETTING_SHOW_PRICES)
    if setting is None:
        db.add(Setting(key=SETTING_SHOW_PRICES, value=show, updated_by=actor.id))
    else:
        setting.value, setting.updated_by, setting.updated_at = show, actor.id, utcnow()
    await record(db, actor, "admin.show_prices", None, None, {"show_prices": show})
    await db.flush()
    return await plans(db)


async def public_plans(db: AsyncSession) -> s.PublicPlans:
    """For the website. Prices stay hidden until an admin turns them on."""
    show = await _show_prices(db)
    rows = (await db.scalars(select(Plan).where(Plan.is_active.is_(True)).order_by(Plan.sort_order))).all()
    return s.PublicPlans(show_prices=show, plans=[
        s.PublicPlan(code=p.code, name=p.name, price_kes_cents=p.price_kes_cents if show else None,
                     price_usd_cents=p.price_usd_cents if show else None,
                     max_domains=p.max_domains, max_mailboxes=p.max_mailboxes,
                     storage_mb_per_mailbox=p.storage_mb_per_mailbox) for p in rows])


# --- Payments, paused mailboxes, activity -----------------------------------------------------------

async def payments(db: AsyncSession, status: str | None, limit: int) -> list[s.AdminPayment]:
    q = (select(Payment, Plan.name, Account.name).join(Plan, Plan.id == Payment.plan_id)
         .join(Account, Account.id == Payment.account_id))
    if status:
        q = q.where(Payment.status == status)
    rows = (await db.execute(q.order_by(Payment.created_at.desc()).limit(limit))).all()
    return [_payment(p, plan, acc) for p, plan, acc in rows]


async def recheck_payment(db: AsyncSession, reference: str, actor: Actor) -> None:
    p = await db.scalar(select(Payment).where(Payment.reference == reference))
    if p is None:
        raise NotFound("Payment not found.")
    if p.provider != "paystack" or p.status not in ("pending", "failed", "abandoned"):
        raise AppError("Only unconfirmed Paystack payments can be checked again.")
    await publish(db, billing_events.PAYMENT_STARTED, "payment", p.id, {"reference": reference})
    await record(db, Actor(type=actor.type, id=actor.id, account_id=p.account_id, ip=actor.ip,
                           user_agent=actor.user_agent), "admin.recheck_payment", "payment", p.id,
                 {"reference": reference})


async def paused_mailboxes(db: AsyncSession) -> list[s.PausedMailbox]:
    rows = (await db.execute(select(Mailbox, Account.name).join(Account, Account.id == Mailbox.account_id)
                             .where(Mailbox.sending_paused_at.is_not(None), Mailbox.deleted_at.is_(None))
                             .order_by(Mailbox.sending_paused_at.desc()))).all()
    return [s.PausedMailbox(id=m.id, account_id=m.account_id, account_name=name, address=m.address,
                            paused_at=m.sending_paused_at, reason=m.sending_paused_reason) for m, name in rows]


async def resume_mailbox(db: AsyncSession, mailbox_id: uuid.UUID, actor: Actor) -> None:
    mb = await db.get(Mailbox, mailbox_id)
    if mb is None:
        raise NotFound("Mailbox not found.")
    await abuse.resume(db, mb.account_id, mb.id, Actor(type=actor.type, id=actor.id, account_id=mb.account_id,
                                                       ip=actor.ip, user_agent=actor.user_agent))


async def activity(db: AsyncSession, limit: int) -> list[s.AdminActivity]:
    rows = (await db.execute(
        select(AuditLog, User.email, Account.name)
        .outerjoin(User, User.id == AuditLog.actor_id).outerjoin(Account, Account.id == AuditLog.account_id)
        .where(AuditLog.action.like("admin.%")).order_by(AuditLog.id.desc()).limit(limit))).all()
    return [s.AdminActivity(id=a.id, created_at=a.created_at, actor_email=email, account_id=a.account_id,
                            account_name=name, action=a.action, meta=a.meta or {}) for a, email, name in rows]


