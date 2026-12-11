"""GET /usage (section 14): domains, mailboxes, aliases and storage against plan limits.

Orchestration layer: it combines several modules' services, so it lives outside any one module."""

from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from app.core.deps import DB, CurrentAccount
from app.modules.accounts.models import Account
from app.modules.aliases import service as aliases
from app.modules.billing import service as billing
from app.modules.billing.models import Subscription
from app.modules.domains import service as domains
from app.modules.mailboxes import service as mailboxes

router = APIRouter(tags=["account"])


class PlanBrief(BaseModel):
    code: str
    name: str
    max_domains: int
    max_mailboxes: int
    max_aliases: int
    storage_mb_per_mailbox: int


class UsageOut(BaseModel):
    plan: PlanBrief
    account_status: str
    period_end: datetime | None
    domains: int
    mailboxes: int
    aliases: int = 0
    storage_used_mb: int
    storage_allowed_mb: int
    mailboxes_near_quota: int


@router.get("/usage", response_model=UsageOut)
async def usage(ctx: CurrentAccount, db: DB) -> UsageOut:
    plan = await billing.account_plan(db, ctx.account_id)
    account = await db.get(Account, ctx.account_id)
    period_end = await db.scalar(select(Subscription.period_end).where(Subscription.account_id == ctx.account_id)
                                 .order_by(Subscription.period_end.desc()).limit(1))
    doms = await domains.list_domains(db, ctx.account_id)
    stats = await mailboxes.usage_totals(db, ctx.account_id)
    return UsageOut(
        plan=PlanBrief.model_validate(plan, from_attributes=True),
        account_status=account.status if account else "unknown",
        period_end=period_end,
        domains=len(doms),
        mailboxes=stats["count"],
        aliases=await aliases.count(db, ctx.account_id),
        storage_used_mb=stats["used_mb"],
        storage_allowed_mb=stats["quota_mb"],
        mailboxes_near_quota=stats["near_quota"],
    )
