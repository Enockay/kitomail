"""Billing service. Phase 1 covers trials and limit checks; payments come in phase 3."""

import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.time import utcnow

from .models import Plan, Subscription

TRIAL_PLAN_CODE = "trial"
TRIAL_DAYS = 7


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
                             period_start=now, period_end=now + timedelta(days=TRIAL_DAYS),
                             provider="manual"))
    return plan


LIMIT_FIELDS = {"domains": "max_domains", "mailboxes": "max_mailboxes", "aliases": "max_aliases"}


async def check_limit(session: AsyncSession, account_id: uuid.UUID, resource: str, current_count: int) -> None:
    """The caller counts its own rows (billing never reads other modules' tables) and passes the count."""
    from app.core.errors import LimitExceeded
    from app.modules.accounts.models import Account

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
