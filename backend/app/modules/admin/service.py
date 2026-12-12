"""Platform admin: every account, plan, payment and paused mailbox across tenants.

Runs in a session where the caller is a verified platform admin and the platform_admin RLS policy is on
(see core.deps.platform_admin). Every change is written to the audit log with the admin as actor.
"""

import uuid
from collections.abc import Sequence
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import func, literal_column, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, Conflict, NotFound
from app.core.ids import uuid7
from app.core.time import utcnow
from app.modules.abuse import service as abuse
from app.modules.accounts import service as accounts_service
from app.modules.accounts.models import Account, Membership
from app.modules.audit.models import AuditLog
from app.modules.audit.service import Actor, record
from app.modules.auth import events as auth_events
from app.modules.auth.models import RefreshToken, User
from app.modules.billing import events as billing_events
from app.modules.billing.models import Payment, Plan, Subscription
from app.modules.billing.periods import REMIND_BEFORE
from app.modules.dns import service as dns_service
from app.modules.domains import service as domains_service
from app.modules.domains.models import Domain
from app.modules.mailboxes import service as mailboxes_service
from app.modules.mailboxes.models import Mailbox
from app.modules.mailboxes.schemas import MailboxPatch
from app.modules.outbox.service import publish
from app.modules.transactional import tracking

from . import schemas as s
from .models import AdminNote, Setting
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
            Payment.status == "success", Payment.currency == "USD", Payment.paid_at >= start,
            Payment.paid_at < end)) or 0)

    paid_until = (select(Subscription.account_id, func.max(Subscription.period_end).label("end"))
                  .group_by(Subscription.account_id).subquery())
    trials_soon = (select(Account.id, Account.name, paid_until.c.end)
                   .join(paid_until, paid_until.c.account_id == Account.id)
                   .where(Account.status == "trial", paid_until.c.end > now, paid_until.c.end <= now + REMIND_BEFORE)
                   .order_by(paid_until.c.end))
    trials_soon_rows = (await db.execute(trials_soon)).all()

    plan_rows = (await db.execute(
        select(Plan.code, Plan.name, Plan.price_usd_cents, func.count(Account.id))
        .outerjoin(Account, (Account.plan_id == Plan.id) & (Account.status != "closed"))
        .group_by(Plan.id).order_by(Plan.sort_order))).all()
    mrr = int(await db.scalar(select(func.coalesce(func.sum(Plan.price_usd_cents), 0))
                              .join(Account, Account.plan_id == Plan.id).where(Account.status == "active")) or 0)
    domains_by_status: dict[str, int] = {st: n for st, n in (await db.execute(
        select(Domain.status, func.count()).where(Domain.deleted_at.is_(None)).group_by(Domain.status))).all()}

    return s.AdminOverview(
        accounts_total=sum(by_status.values()),
        accounts_by_status=by_status,
        signups_last_7_days=await db.scalar(select(func.count()).select_from(Account)
                                            .where(Account.created_at >= now - timedelta(days=7))) or 0,
        domains_active=domains_by_status.get("active", 0) + domains_by_status.get("degraded", 0),
        mailboxes_total=await db.scalar(select(func.count()).select_from(Mailbox)
                                        .where(Mailbox.deleted_at.is_(None))) or 0,
        revenue_this_month_cents=await revenue(this_month, now + timedelta(days=1)),
        revenue_last_month_cents=await revenue(last_month, this_month),
        payments_pending=await db.scalar(select(func.count()).select_from(Payment).where(
            Payment.status == "pending", Payment.created_at > now - timedelta(days=2))) or 0,
        mailboxes_paused=await db.scalar(select(func.count()).select_from(Mailbox).where(
            Mailbox.sending_paused_at.is_not(None), Mailbox.deleted_at.is_(None))) or 0,
        trials_ending_soon=len(trials_soon_rows),
        mrr_usd_cents=mrr,
        revenue_total_cents=int(await db.scalar(select(func.coalesce(func.sum(Payment.amount_cents), 0))
                                                .where(Payment.status == "success",
                                                       Payment.currency == "USD")) or 0),
        storage_used_mb=int(await db.scalar(select(func.coalesce(func.sum(Mailbox.used_mb), 0))
                                            .where(Mailbox.deleted_at.is_(None))) or 0),
        domains_by_status=domains_by_status,
        signups_daily=await _signups_daily(db, now),
        revenue_monthly=await _revenue_monthly(db, now),
        plans=[s.PlanCount(code=c, name=n, price_usd_cents=p, accounts=k) for c, n, p, k in plan_rows],
        recent_signups=[_row(r) for r in (await db.execute(
            _account_rows().order_by(Account.created_at.desc()).limit(6))).all()],
        recent_payments=await payments(db, None, 6),
        attention=await _attention(db, now, trials_soon_rows),
    )


LOCAL_TZ = "Africa/Nairobi"   # day and month buckets follow the customers' clock


async def _signups_daily(db: AsyncSession, now: datetime, days: int = 30) -> list[s.DayCount]:
    local_day = func.date(func.timezone(LOCAL_TZ, Account.created_at))
    rows: dict[date, int] = {d: int(n) for d, n in (await db.execute(select(local_day, func.count()).where(
        Account.created_at >= now - timedelta(days=days + 1)).group_by(local_day))).all()}
    today = await db.scalar(select(func.date(func.timezone(LOCAL_TZ, func.now())))) or now.date()
    return [s.DayCount(day=d, count=int(rows.get(d, 0)))
            for d in (today - timedelta(days=i) for i in range(days - 1, -1, -1))]


async def _revenue_monthly(db: AsyncSession, now: datetime, months: int = 6) -> list[s.MonthAmount]:
    month = func.to_char(func.timezone(LOCAL_TZ, Payment.paid_at), literal_column("'YYYY-MM'"))
    since = _month_start(now - timedelta(days=31 * (months - 1)))
    rows = {m: (int(a), int(n)) for m, a, n in (await db.execute(
        select(month, func.sum(Payment.amount_cents), func.count()).where(
            Payment.status == "success", Payment.currency == "USD", Payment.paid_at >= since)
        .group_by(month))).all()}
    out: list[s.MonthAmount] = []
    y, m = now.year, now.month
    keys = []
    for _ in range(months):
        keys.append(f"{y:04d}-{m:02d}")
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    for key in reversed(keys):
        amount, count = rows.get(key, (0, 0))
        out.append(s.MonthAmount(month=key, amount_cents=amount, payments=count))
    return out


async def _attention(db: AsyncSession, now: datetime, trials_soon: Sequence[Any]) -> list[s.Attention]:
    items = [s.Attention(kind="trial_ending", account_id=i, account_name=n, detail="Trial ends soon", at=end)
             for i, n, end in trials_soon]
    items += [s.Attention(kind="past_due", account_id=a.id, account_name=a.name, detail="Plan ended, not renewed",
                          at=a.updated_at) for a in (await db.scalars(
                              select(Account).where(Account.status == "past_due")
                              .order_by(Account.updated_at.desc()).limit(10))).all()]
    items += [s.Attention(kind="payment_failed", account_id=p.account_id, account_name=n,
                          detail=f"Payment {p.status}: {p.error or 'not completed'}"[:120], at=p.created_at)
              for p, n in (await db.execute(
                  select(Payment, Account.name).join(Account, Account.id == Payment.account_id)
                  .where(Payment.status.in_(("failed", "abandoned")), Payment.created_at > now - timedelta(days=7))
                  .order_by(Payment.created_at.desc()).limit(10))).all()]
    items += [s.Attention(kind="domain_error", account_id=d.account_id, account_name=n,
                          detail=f"{d.name}: {d.error or d.status}"[:120], at=d.updated_at)
              for d, n in (await db.execute(
                  select(Domain, Account.name).join(Account, Account.id == Domain.account_id)
                  .where(Domain.deleted_at.is_(None), Domain.status.in_(("error", "degraded")))
                  .order_by(Domain.updated_at.desc()).limit(10))).all()]
    items += [s.Attention(kind="sending_paused", account_id=m.account_id, account_name=n,
                          detail=f"{m.address}: sending paused", at=m.sending_paused_at)
              for m, n in (await db.execute(
                  select(Mailbox, Account.name).join(Account, Account.id == Mailbox.account_id)
                  .where(Mailbox.sending_paused_at.is_not(None), Mailbox.deleted_at.is_(None))
                  .order_by(Mailbox.sending_paused_at.desc()).limit(10))).all()]
    return items[:25]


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
                   paid_until.label("paid_until"), domains.label("domains"), mailboxes.label("mailboxes"),
                   User.last_login_at)
            .join(User, User.id == Account.owner_user_id)
            .outerjoin(Plan, Plan.id == Account.plan_id))


def _row(r: Any) -> s.AdminAccountRow:
    a, email, full_name, code, plan_name, paid_until, domains, mailboxes, last_login = r
    return s.AdminAccountRow(id=a.id, name=a.name, owner_email=email, owner_name=full_name, status=a.status,
                             plan_code=code, plan_name=plan_name, paid_until=paid_until,
                             domains=domains or 0, mailboxes=mailboxes or 0, created_at=a.created_at,
                             country=a.country, last_login_at=last_login)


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
    counts: dict[str, int] = {st: n for st, n in (await db.execute(
        select(Account.status, func.count()).group_by(Account.status))).all()}
    return s.AdminAccountList(items=[_row(r) for r in rows], total=total, counts=counts)


async def _account_row(db: AsyncSession, account_id: uuid.UUID) -> s.AdminAccountRow:
    r = (await db.execute(_account_rows().where(Account.id == account_id))).first()
    if r is None:
        raise NotFound("Account not found.")
    return _row(r)


def _payment(p: Payment, plan_name: str, account_name: str) -> s.AdminPayment:
    return s.AdminPayment(id=p.id, account_id=p.account_id, account_name=account_name, reference=p.reference,
                          plan_name=plan_name, months=p.months, amount_cents=p.amount_cents, currency=p.currency,
                          provider=p.provider, status=p.status, channel=p.channel, paid_at=p.paid_at,
                          period_end=p.period_end, error=p.error, created_at=p.created_at, kind=p.kind,
                          api_emails=p.api_emails)


async def account_detail(db: AsyncSession, account_id: uuid.UUID) -> s.AdminAccountDetail:
    row = await _account_row(db, account_id)
    acc = await db.get(Account, account_id)
    assert acc is not None
    plan = await db.get(Plan, acc.plan_id) if acc.plan_id else None
    now = utcnow()
    members = (await db.execute(select(Membership.role, User).join(User, User.id == Membership.user_id)
                                .where(Membership.account_id == account_id).order_by(Membership.created_at))).all()
    domains = (await db.scalars(select(Domain).where(Domain.account_id == account_id, Domain.deleted_at.is_(None))
                                .order_by(Domain.created_at))).all()
    mailboxes = (await db.scalars(select(Mailbox).where(
        Mailbox.account_id == account_id,
        or_(Mailbox.deleted_at.is_(None), Mailbox.purge_after > now)).order_by(Mailbox.address))).all()
    subs = (await db.execute(select(Subscription, Plan.name).join(Plan, Plan.id == Subscription.plan_id)
                             .where(Subscription.account_id == account_id)
                             .order_by(Subscription.period_end.desc()).limit(20))).all()
    pays = (await db.execute(select(Payment, Plan.name).join(Plan, Plan.id == Payment.plan_id)
                             .where(Payment.account_id == account_id)
                             .order_by(Payment.created_at.desc()).limit(50))).all()
    revenue, paid_count = (await db.execute(select(func.coalesce(func.sum(Payment.amount_cents), 0), func.count())
                                            .where(Payment.account_id == account_id, Payment.currency == "USD",
                                                   Payment.status == "success"))).one()
    notes = (await db.execute(select(AdminNote, User.email).outerjoin(User, User.id == AdminNote.author_id)
                              .where(AdminNote.account_id == account_id)
                              .order_by(AdminNote.created_at.desc()).limit(100))).all()
    live = [m for m in mailboxes if m.deleted_at is None]
    return s.AdminAccountDetail(
        account=row,
        profile=s.AdminProfile(slug=acc.slug, billing_email=acc.billing_email, country=acc.country,
                               currency=acc.currency, trial_ends_at=acc.trial_ends_at, closed_at=acc.closed_at,
                               owner_user_id=acc.owner_user_id),
        limits=s.AdminLimits(max_domains=plan.max_domains, max_mailboxes=plan.max_mailboxes,
                             storage_mb_per_mailbox=plan.storage_mb_per_mailbox,
                             outbound_per_day_per_mailbox=plan.outbound_per_day_per_mailbox) if plan else None,
        totals=s.AdminTotals(lifetime_revenue_cents=int(revenue), payments_success=int(paid_count),
                             storage_used_mb=sum(m.used_mb for m in live),
                             storage_quota_mb=sum(m.quota_mb for m in live)),
        notes=[s.AdminNoteOut(id=n.id, body=n.body, author_email=email, created_at=n.created_at) for n, email in notes],
        members=[s.AdminMember(user_id=u.id, email=u.email, full_name=u.full_name, phone=u.phone, role=role,
                               is_active=u.is_active, email_verified=u.email_verified_at is not None,
                               two_step=u.totp_enabled, is_platform_admin=u.is_platform_admin,
                               last_login_at=u.last_login_at, created_at=u.created_at) for role, u in members],
        domains=[s.AdminDomain(id=d.id, name=d.name, status=d.status, health=d.health, dns_mode=d.dns_mode,
                               error=d.error, activated_at=d.activated_at, last_dns_check_at=d.last_dns_check_at,
                               created_at=d.created_at) for d in domains],
        mailboxes=[s.AdminMailbox(id=m.id, address=m.address, display_name=m.display_name, status=m.status,
                                  desired_state=m.desired_state, purge_after=m.purge_after, created_at=m.created_at,
                                  used_mb=m.used_mb, quota_mb=m.quota_mb,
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
    amount_cents = round(body.amount_usd * 100)
    if body.months >= 1:
        db.add(Payment(account_id=account_id, plan_id=plan.id, months=body.months, amount_cents=amount_cents,
                       currency="USD", provider="manual", reference=f"man_{uuid7().hex[:24]}", status="success",
                       channel=body.channel, paid_at=now, period_end=end, created_by=actor.id))
    await record(db, actor, "admin.add_time", "account", account_id,
                 {"plan": plan.code, "months": body.months, "days": body.days, "amount_cents": amount_cents,
                  "currency": "USD", "channel": body.channel, "note": body.note, "until": end.isoformat()})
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


# --- Create, edit, close, reopen -------------------------------------------------------------------

async def create_customer(db: AsyncSession, body: s.CustomerIn, actor: Actor) -> s.AdminAccountDetail:
    """A customer set up by an admin (for example after a sales call). They get an email to choose a password."""
    from app.core.security import hash_password, new_token

    if await db.scalar(select(User.id).where(User.email == body.email)):
        raise Conflict("Someone already uses this email. Search for them in Customers.")
    plan = await _plan(db, body.plan_code)
    user = User(email=body.email, full_name=body.full_name.strip(), phone=(body.phone or None),
                password_hash=hash_password(new_token(32)))   # unusable until they set their own
    db.add(user)
    await db.flush()
    account = await accounts_service.create_account(db, owner_id=user.id, name=body.account_name.strip(),
                                                    billing_email=body.email, country=body.country)
    if plan.code != "trial":
        account.plan_id = plan.id
    if body.send_invite:
        await publish(db, auth_events.USER_INVITED, "user", user.id,
                      {"user_id": str(user.id), "account_name": account.name})
    await record(db, replace_account(actor, account.id), "admin.create_customer", "account", account.id,
                 {"email": body.email, "plan": plan.code, "invited": body.send_invite})
    await db.flush()
    return await account_detail(db, account.id)


def _suspend_patch(suspended: bool) -> MailboxPatch:
    return MailboxPatch(display_name=None, quota_mb=None, suspended=suspended)


def replace_account(actor: Actor, account_id: uuid.UUID) -> Actor:
    return Actor(type=actor.type, id=actor.id, account_id=account_id, ip=actor.ip, user_agent=actor.user_agent)


async def update_account(db: AsyncSession, account_id: uuid.UUID, body: s.AccountPatch,
                         actor: Actor) -> s.AdminAccountDetail:
    account = await _lock_account(db, account_id)
    owner = await db.get(User, account.owner_user_id)
    assert owner is not None
    data = body.model_dump(exclude_unset=True)
    changes: dict[str, Any] = {}

    def put(obj: Any, attr: str, key: str, value: Any) -> None:
        if getattr(obj, attr) != value:
            changes[key] = [getattr(obj, attr), value]
            setattr(obj, attr, value)

    if data.get("name"):
        put(account, "name", "name", data["name"].strip())
    if "billing_email" in data and data["billing_email"]:
        put(account, "billing_email", "billing_email", str(data["billing_email"]))
    if "country" in data:
        c = (data["country"] or "").strip().upper() or None
        if c is not None and (len(c) != 2 or not c.isalpha()):
            raise AppError("Use a two-letter country code, like KE.", {"field": "country"})
        put(account, "country", "country", c)
    if data.get("owner_full_name"):
        put(owner, "full_name", "owner_full_name", data["owner_full_name"].strip())
    if "owner_phone" in data:
        put(owner, "phone", "owner_phone", (data["owner_phone"] or "").strip() or None)
    if data.get("owner_email") and str(data["owner_email"]).lower() != owner.email.lower():
        new_email = str(data["owner_email"])
        if await db.scalar(select(User.id).where(User.email == new_email)):
            raise Conflict("Someone already uses this email.", {"field": "owner_email"})
        changes["owner_email"] = [owner.email, new_email]
        owner.email, owner.email_verified_at = new_email, None
        await publish(db, auth_events.USER_REGISTERED, "user", owner.id, {"user_id": str(owner.id)})
    if changes:
        await record(db, actor, "admin.update_customer", "account", account_id, {"changes": changes})
    await db.flush()
    return await account_detail(db, account_id)


async def close_account(db: AsyncSession, account_id: uuid.UUID, reason: str, actor: Actor) -> s.AdminAccountDetail:
    """Stops everything but deletes nothing: sending and sign-in to mailboxes stop, and it can be reopened."""
    account = await _lock_account(db, account_id)
    if account.status == "closed":
        raise AppError("This account is already closed.")
    was = account.status
    account.status, account.closed_at = "closed", utcnow()
    stopped = []
    for mb in (await db.scalars(select(Mailbox).where(Mailbox.account_id == account_id, Mailbox.deleted_at.is_(None),
                                                      Mailbox.desired_state == "active"))).all():
        await mailboxes_service.update(db, account_id, mb.id, _suspend_patch(True), actor)
        stopped.append(str(mb.id))
    await record(db, actor, "admin.close", "account", account_id, {"reason": reason, "was": was, "mailboxes": stopped})
    await db.flush()
    return await account_detail(db, account_id)


async def reopen_account(db: AsyncSession, account_id: uuid.UUID, actor: Actor) -> s.AdminAccountDetail:
    account = await _lock_account(db, account_id)
    if account.status != "closed":
        raise AppError("This account is not closed.")
    latest = (await db.execute(select(Subscription.status, Subscription.period_end)
                               .where(Subscription.account_id == account_id)
                               .order_by(Subscription.period_end.desc()).limit(1))).first()
    account.status = restored_status(latest[0] if latest else None, latest[1] if latest else None, utcnow())
    account.closed_at = None
    closed = await db.scalar(select(AuditLog).where(AuditLog.account_id == account_id, AuditLog.action == "admin.close")
                             .order_by(AuditLog.id.desc()).limit(1))
    for mid in (closed.meta.get("mailboxes", []) if closed else []):
        mb = await db.get(Mailbox, uuid.UUID(mid))
        if mb and mb.deleted_at is None and mb.desired_state == "suspended":
            await mailboxes_service.update(db, account_id, mb.id, _suspend_patch(False), actor)
    await record(db, actor, "admin.reopen", "account", account_id, {"now": account.status})
    await db.flush()
    return await account_detail(db, account_id)


async def add_note(db: AsyncSession, account_id: uuid.UUID, body: str, actor: Actor) -> s.AdminAccountDetail:
    await _account_row(db, account_id)
    db.add(AdminNote(account_id=account_id, author_id=actor.id, body=body.strip()))
    await db.flush()
    return await account_detail(db, account_id)


async def delete_note(db: AsyncSession, account_id: uuid.UUID, note_id: uuid.UUID) -> s.AdminAccountDetail:
    note = await db.get(AdminNote, note_id)
    if note is None or note.account_id != account_id:
        raise NotFound("Note not found.")
    await db.delete(note)
    await db.flush()
    return await account_detail(db, account_id)


async def account_activity(db: AsyncSession, account_id: uuid.UUID, limit: int) -> list[s.AdminActivity]:
    """Everything that happened in this account: the customer's own actions and ours."""
    rows = (await db.execute(
        select(AuditLog, User.email, Account.name)
        .outerjoin(User, User.id == AuditLog.actor_id).outerjoin(Account, Account.id == AuditLog.account_id)
        .where(AuditLog.account_id == account_id).order_by(AuditLog.id.desc()).limit(limit))).all()
    return [s.AdminActivity(id=a.id, created_at=a.created_at, actor_email=email, account_id=a.account_id,
                            account_name=name, action=a.action, meta=a.meta or {}) for a, email, name in rows]


# --- People, mailboxes and domains inside an account ---------------------------------------------------

async def _member(db: AsyncSession, account_id: uuid.UUID, user_id: uuid.UUID) -> User:
    user = await db.scalar(select(User).join(Membership, Membership.user_id == User.id)
                           .where(Membership.account_id == account_id, User.id == user_id))
    if user is None:
        raise NotFound("This person is not in this account.")
    return user


async def send_login_link(db: AsyncSession, account_id: uuid.UUID, user_id: uuid.UUID, actor: Actor) -> None:
    """Emails a link to choose a new password (works for 7 days), for people who are locked out."""
    user = await _member(db, account_id, user_id)
    if not user.is_active:
        raise AppError("Turn sign-in back on for this person first.")
    account = await db.get(Account, account_id)
    await publish(db, auth_events.USER_INVITED, "user", user.id,
                  {"user_id": str(user.id), "account_name": account.name if account else "KitoMail"})
    await record(db, actor, "admin.send_login_link", "user", user.id, {"email": user.email})


async def sign_out_everywhere(db: AsyncSession, account_id: uuid.UUID, user_id: uuid.UUID, actor: Actor) -> None:
    user = await _member(db, account_id, user_id)
    await db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
                     .values(revoked_at=utcnow()))
    await record(db, actor, "admin.sign_out", "user", user.id, {"email": user.email})


async def set_member_active(db: AsyncSession, account_id: uuid.UUID, user_id: uuid.UUID, active: bool,
                            actor: Actor) -> s.AdminAccountDetail:
    user = await _member(db, account_id, user_id)
    if user.id == actor.id:
        raise AppError("You cannot turn off your own sign-in.")
    if user.is_platform_admin and not active:
        raise AppError("Remove admin rights from this person before turning off their sign-in.")
    if user.is_active != active:
        user.is_active = active
        if not active:
            await db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id,
                                                        RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))
        await record(db, actor, "admin.enable_user" if active else "admin.disable_user", "user", user.id,
                     {"email": user.email})
    await db.flush()
    return await account_detail(db, account_id)


async def mailbox_suspend(db: AsyncSession, account_id: uuid.UUID, mailbox_id: uuid.UUID, suspended: bool,
                          actor: Actor) -> s.AdminAccountDetail:
    await mailboxes_service.update(db, account_id, mailbox_id, _suspend_patch(suspended), actor)
    await record(db, actor, "admin.mailbox_suspend" if suspended else "admin.mailbox_unsuspend", "mailbox",
                 mailbox_id)
    await db.flush()
    return await account_detail(db, account_id)


async def mailbox_delete(db: AsyncSession, account_id: uuid.UUID, mailbox_id: uuid.UUID,
                         actor: Actor) -> s.AdminAccountDetail:
    mb = await mailboxes_service.delete(db, account_id, mailbox_id, actor)
    await record(db, actor, "admin.mailbox_delete", "mailbox", mailbox_id, {"address": mb.address})
    await db.flush()
    return await account_detail(db, account_id)


async def mailbox_restore(db: AsyncSession, account_id: uuid.UUID, mailbox_id: uuid.UUID,
                          actor: Actor) -> s.AdminAccountDetail:
    mb = await mailboxes_service.restore(db, account_id, mailbox_id, actor)
    await record(db, actor, "admin.mailbox_restore", "mailbox", mailbox_id, {"address": mb.address})
    await db.flush()
    return await account_detail(db, account_id)


async def mailbox_password(db: AsyncSession, account_id: uuid.UUID, mailbox_id: uuid.UUID,
                           actor: Actor) -> s.AdminPasswordOut:
    """A new generated password, shown once to the admin to pass to the customer."""
    password = await mailboxes_service.reset_password(db, account_id, mailbox_id, None, actor)
    await record(db, actor, "admin.mailbox_password", "mailbox", mailbox_id)
    return s.AdminPasswordOut(password=password)


async def domain_retry(db: AsyncSession, account_id: uuid.UUID, domain_id: uuid.UUID,
                       actor: Actor) -> s.AdminAccountDetail:
    d = await domains_service.retry(db, account_id, domain_id)
    await record(db, actor, "admin.domain_retry", "domain", domain_id, {"domain": d.name})
    await db.flush()
    return await account_detail(db, account_id)


async def domain_check(db: AsyncSession, account_id: uuid.UUID, domain_id: uuid.UUID, actor: Actor) -> None:
    d = await domains_service.get_domain(db, account_id, domain_id)
    await dns_service.request_check(db, d.id)
    await record(db, actor, "admin.domain_check", "domain", domain_id, {"domain": d.name})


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
                    outbound_per_day_per_mailbox=p.outbound_per_day_per_mailbox,
                    api_emails_per_month=p.api_emails_per_month, is_active=p.is_active,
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
                     storage_mb_per_mailbox=p.storage_mb_per_mailbox,
                     api_emails_per_month=p.api_emails_per_month) for p in rows])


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


async def api_paused_accounts(db: AsyncSession) -> list[s.ApiPausedAccount]:
    """Accounts whose Email API sending we stopped, with the numbers that tripped it."""
    accounts = (await db.scalars(select(Account).where(Account.api_paused_at.is_not(None))
                                 .order_by(Account.api_paused_at.desc()))).all()
    out = []
    for a in accounts:
        assert a.api_paused_at is not None
        sent, bounced, complained = await db.run_sync(tracking.rates, a.id)
        out.append(s.ApiPausedAccount(account_id=a.id, account_name=a.name, paused_at=a.api_paused_at,
                                      reason=a.api_paused_reason, sent_7d=sent, bounced_7d=bounced,
                                      complained_7d=complained))
    return out


async def resume_api(db: AsyncSession, account_id: uuid.UUID, actor: Actor) -> None:
    account = await db.get(Account, account_id)
    if account is None:
        raise NotFound("Account not found.")
    if account.api_paused_at is None:
        return
    reason = account.api_paused_reason
    account.api_paused_at = account.api_paused_reason = None
    await record(db, actor, "admin.api_resume", "account", account_id, {"was_paused_for": reason})


async def activity(db: AsyncSession, limit: int) -> list[s.AdminActivity]:
    rows = (await db.execute(
        select(AuditLog, User.email, Account.name)
        .outerjoin(User, User.id == AuditLog.actor_id).outerjoin(Account, Account.id == AuditLog.account_id)
        .where(AuditLog.action.like("admin.%")).order_by(AuditLog.id.desc()).limit(limit))).all()
    return [s.AdminActivity(id=a.id, created_at=a.created_at, actor_email=email, account_id=a.account_id,
                            account_name=name, action=a.action, meta=a.meta or {}) for a, email, name in rows]




# --- Backups (written by infra/mailstack/server/backup-report.sh on the server) -----------------------------

BACKUP_LATE_AFTER = timedelta(hours=30)
BACKUP_STUCK_AFTER = timedelta(hours=4)
_BACKUP_EMPTY = {
    "local": ("never_run", "No backup has reported yet. The nightly job records its progress here after its next run."),
    "offsite": ("not_set_up", "Off-site copies are not set up yet."),
}


def backup_part(kind: str, raw: dict[str, Any] | None, now: datetime) -> s.BackupPart:
    if not raw:
        state, detail = _BACKUP_EMPTY[kind]
        return s.BackupPart(state=state, detail=detail)
    part = s.BackupPart.model_validate(raw)
    if part.state == "running" and part.started_at and now - part.started_at > BACKUP_STUCK_AFTER:
        part.state = "failed"
        part.detail = f"Stopped without finishing (last step: {part.detail}). See /var/log/kitomail-backup.log."
    elif part.state == "ok" and part.last_ok_at and now - part.last_ok_at > BACKUP_LATE_AFTER:
        part.state = "late"
        part.detail = "No backup has finished in over a day. Check the server's cron and /var/log/kitomail-backup.log."
    return part


async def backups(db: AsyncSession) -> s.BackupsOut:
    setting = await db.get(Setting, "backup_status")
    value = setting.value if setting and isinstance(setting.value, dict) else {}
    now = utcnow()
    def items(kind: str) -> list[Any]:
        part = value.get(kind)
        return part.get("items") or [] if isinstance(part, dict) else []

    return s.BackupsOut(local=backup_part("local", value.get("local"), now),
                        offsite=backup_part("offsite", value.get("offsite"), now),
                        restore_points=[s.RestorePoint.model_validate(i) for i in items("offsite")],
                        local_copies=[s.LocalCopy.model_validate(i) for i in items("local")],
                        history=[s.BackupRun.model_validate(h) for h in value.get("history") or []])
