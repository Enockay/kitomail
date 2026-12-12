"""Billing service. Phase 1 covers trials and limit checks; payments come in phase 3."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFound
from app.core.time import utcnow

from .models import Payment, Plan, Subscription
from .periods import add_months

if TYPE_CHECKING:
    from app.modules.audit.service import Actor

    from .schemas import BillingOut, PaymentOut

TRIAL_PLAN_CODE = "trial"
TRIAL_MONTHS = 1


async def get_plan_by_code(session: AsyncSession, code: str) -> Plan:
    plan = await session.scalar(select(Plan).where(Plan.code == code, Plan.is_active.is_(True)))
    if plan is None:
        raise AppError(f"Plan '{code}' is not configured. Run scripts/seed_plans.py.")
    return plan


async def start_trial(session: AsyncSession, account_id: uuid.UUID) -> Plan:
    """Caller must have scoped the session to account_id (subscriptions is under RLS)."""
    plan = await get_plan_by_code(session, TRIAL_PLAN_CODE)
    now = utcnow()
    session.add(Subscription(account_id=account_id, plan_id=plan.id, status="trialing",
                             period_start=now, period_end=add_months(now, TRIAL_MONTHS),
                             provider="manual"))
    return plan


LIMIT_FIELDS = {"domains": "max_domains", "mailboxes": "max_mailboxes", "aliases": "max_aliases"}


async def check_limit(session: AsyncSession, account_id: uuid.UUID, resource: str, current_count: int) -> None:
    """The caller counts its own rows (billing never reads other modules' tables) and passes the count."""
    from app.core.errors import LimitExceeded
    from app.modules.accounts.models import Account

    from .periods import GOOD_STANDING

    account = await session.get(Account, account_id)
    if account is not None and account.status not in GOOD_STANDING:
        raise LimitExceeded("Your subscription has ended. Renew it on the Billing page to add more.",
                            {"resource": resource, "account_status": account.status})
    plan = await session.scalar(select(Plan).join(Account, Account.plan_id == Plan.id)
                                .where(Account.id == account_id))
    if plan is None:
        raise LimitExceeded("Your account has no active plan.")
    limit = getattr(plan, LIMIT_FIELDS[resource])
    if current_count >= limit:
        raise LimitExceeded(f"Your {plan.name} plan allows {limit} {resource}. Upgrade to add more.",
                            {"resource": resource, "limit": limit})


async def account_plan(session: AsyncSession, account_id: uuid.UUID) -> Plan:
    from app.modules.accounts.models import Account

    plan = await session.scalar(select(Plan).join(Account, Account.plan_id == Plan.id)
                                .where(Account.id == account_id))
    if plan is None:
        raise AppError("Your account has no active plan.")
    return plan


# --- Payments (Paystack) ---------------------------------------------------------------------------

async def paid_until(session: AsyncSession, account_id: uuid.UUID) -> datetime | None:
    return await session.scalar(select(func.max(Subscription.period_end)).where(Subscription.account_id == account_id))


async def summary(session: AsyncSession, account_id: uuid.UUID) -> "BillingOut":
    from app.config import settings
    from app.modules.accounts.models import Account

    from .schemas import BillingOut, BillingPlanOut, PaymentOut

    account = await session.get(Account, account_id)
    plan = await account_plan(session, account_id)
    plans = (await session.scalars(select(Plan).where(Plan.is_active.is_(True), Plan.code != TRIAL_PLAN_CODE,
                                                      Plan.price_usd_cents > 0).order_by(Plan.sort_order))).all()
    rows = (await session.execute(
        select(Payment, Plan).join(Plan, Plan.id == Payment.plan_id)
        .where(Payment.account_id == account_id).order_by(Payment.created_at.desc()).limit(20))).all()
    return BillingOut(
        account_status=account.status if account else "unknown",
        plan=BillingPlanOut.model_validate(plan, from_attributes=True),
        paid_until=await paid_until(session, account_id),
        payments_enabled=bool(settings.paystack_secret_key),
        plans=[BillingPlanOut.model_validate(p, from_attributes=True) for p in plans],
        payments=[PaymentOut(id=p.id, reference=p.reference, plan_code=pl.code, plan_name=pl.name, months=p.months,
                             amount_cents=p.amount_cents, currency=p.currency, status=p.status, channel=p.channel,
                             paid_at=p.paid_at, period_end=p.period_end, error=p.error, created_at=p.created_at,
                             kind=p.kind, api_emails=p.api_emails)
                  for p, pl in rows],
    )


async def checkout(session: AsyncSession, account_id: uuid.UUID, email: str, plan_code: str, months: int,
                   actor: "Actor") -> tuple[str, str]:
    """Record a pending payment and open a Paystack checkout. Returns (reference, checkout URL)."""
    from starlette.concurrency import run_in_threadpool

    from app.config import settings
    from app.core.ids import uuid7
    from app.modules.audit.service import record
    from app.modules.transactional.pricing import CURRENCY

    from .paystack import Paystack, PaystackError

    plan = await get_plan_by_code(session, plan_code)
    if plan.code == TRIAL_PLAN_CODE or plan.price_usd_cents <= 0:
        raise AppError("This plan cannot be bought yet.", {"field": "plan_code"})
    reference = f"km_{uuid7().hex[:24]}"
    payment = Payment(account_id=account_id, plan_id=plan.id, months=months, amount_cents=plan.price_usd_cents * months,
                      currency=CURRENCY, provider="paystack", reference=reference, status="pending",
                      created_by=actor.id)
    session.add(payment)
    await session.flush()
    try:
        url = await run_in_threadpool(lambda: Paystack().initialize(
            email=email, amount_cents=payment.amount_cents, currency=CURRENCY, reference=reference,
            callback_url=f"{settings.app_origin}/billing/return",
            metadata={"account_id": str(account_id), "plan": plan.code, "months": months}))
    except PaystackError as exc:
        payment.status, payment.error = "failed", str(exc)[:300]
        raise AppError(f"Could not open the payment page: {exc}") from exc
    await record(session, actor, "billing.checkout", "payment", payment.id,
                 {"plan": plan.code, "months": months, "amount_cents": payment.amount_cents})
    return reference, url


async def buy_emails(session: AsyncSession, account_id: uuid.UUID, email: str, amount_usd: float,
                     actor: "Actor") -> tuple[str, str]:
    """Open a Paystack checkout for Email API emails. The number of emails is worked out from the amount at
    today's price and fixed on the payment, so a later price change does not alter what was paid for."""
    from starlette.concurrency import run_in_threadpool

    from app.config import settings
    from app.core.ids import uuid7
    from app.modules.audit.service import record
    from app.modules.transactional.pricing import CURRENCY, get_pricing

    from .paystack import Paystack, PaystackError

    pricing = await get_pricing(session)
    cents = round(amount_usd * 100)
    if abs(cents - amount_usd * 100) > 1e-6 or not pricing.min_usd * 100 <= cents <= pricing.max_usd * 100:
        raise AppError(f"Enter an amount in dollars and cents between ${pricing.min_usd:,} and ${pricing.max_usd:,}.",
                       {"field": "amount_usd", "min": pricing.min_usd, "max": pricing.max_usd})
    emails = pricing.emails_for(cents / 100)
    plan = await account_plan(session, account_id)
    reference = f"km_{uuid7().hex[:24]}"
    payment = Payment(account_id=account_id, plan_id=plan.id, months=1, amount_cents=cents,
                      currency=CURRENCY, provider="paystack", reference=reference, status="pending",
                      created_by=actor.id, kind="api_emails", api_emails=emails)
    session.add(payment)
    await session.flush()
    try:
        url = await run_in_threadpool(lambda: Paystack().initialize(
            email=email, amount_cents=payment.amount_cents, currency=CURRENCY, reference=reference,
            callback_url=f"{settings.app_origin}/billing/return",
            metadata={"account_id": str(account_id), "kind": "api_emails", "emails": emails}))
    except PaystackError as exc:
        payment.status, payment.error = "failed", str(exc)[:300]
        raise AppError(f"Could not open the payment page: {exc}") from exc
    await record(session, actor, "billing.buy_emails", "payment", payment.id,
                 {"emails": emails, "amount_cents": payment.amount_cents})
    return reference, url


async def get_payment(session: AsyncSession, account_id: uuid.UUID, reference: str) -> "PaymentOut":
    from .schemas import PaymentOut

    row = (await session.execute(select(Payment, Plan).join(Plan, Plan.id == Payment.plan_id)
                                 .where(Payment.account_id == account_id, Payment.reference == reference))).first()
    if row is None:
        raise NotFound("Payment not found.")
    p, pl = row
    return PaymentOut(id=p.id, reference=p.reference, plan_code=pl.code, plan_name=pl.name, months=p.months,
                      amount_cents=p.amount_cents, currency=p.currency, status=p.status, channel=p.channel,
                      paid_at=p.paid_at, period_end=p.period_end, error=p.error, created_at=p.created_at,
                      kind=p.kind, api_emails=p.api_emails)
