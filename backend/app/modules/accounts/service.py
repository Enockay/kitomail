import re
import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import set_tenant
from app.modules.billing import service as billing

from .models import Account, Membership


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "account"
    return f"{base}-{secrets.token_hex(3)}"


async def create_account(session: AsyncSession, *, owner_id: uuid.UUID, name: str,
                         billing_email: str, country: str | None = None) -> Account:
    """Creates the tenant, the owner membership and the trial, in the caller's transaction."""
    currency = "KES" if (country or "").upper() == "KE" else "USD"
    account = Account(name=name, slug=_slugify(name), owner_user_id=owner_id, status="trial",
                      country=(country or None), currency=currency, billing_email=billing_email)
    session.add(account)
    await session.flush()
    session.add(Membership(account_id=account.id, user_id=owner_id, role="owner"))
    await set_tenant(session, account.id)
    plan = await billing.start_trial(session, account.id)
    account.plan_id = plan.id
    return account


async def default_account_id(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID | None:
    return await session.scalar(
        select(Membership.account_id).where(Membership.user_id == user_id)
        .order_by(Membership.created_at).limit(1))


async def list_memberships(session: AsyncSession, user_id: uuid.UUID) -> list[tuple[Account, str]]:
    rows = await session.execute(
        select(Account, Membership.role).join(Membership, Membership.account_id == Account.id)
        .where(Membership.user_id == user_id).order_by(Membership.created_at))
    return [(a, r) for a, r in rows.all()]
