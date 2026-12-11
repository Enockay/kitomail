"""Request dependencies: current user, current account (sets the RLS tenant), role checks."""

import uuid
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, Header, Request
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import EmailNotVerified, Forbidden, Unauthorized
from app.core.security import decode_access_token
from app.db.session import get_db, set_tenant
from app.modules.accounts.models import Membership
from app.modules.audit.service import Actor
from app.modules.auth.models import User

# scope="function": the transaction commits when the endpoint returns, before the response is sent.
# With the default scope the commit ran after the response, so a client could act on data not yet saved.
DB = Annotated[AsyncSession, Depends(get_db, scope="function")]


async def current_user(request: Request, db: DB,
                       authorization: Annotated[str | None, Header()] = None) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise Unauthorized("Sign in to continue.")
    claims = decode_access_token(authorization.split(" ", 1)[1])
    user = await db.get(User, uuid.UUID(claims["sub"]))
    if not user or not user.is_active:
        raise Unauthorized("This user is not active.")
    request.state.claims = claims
    return user


CurrentUser = Annotated[User, Depends(current_user)]


@dataclass(frozen=True)
class AccountContext:
    account_id: uuid.UUID
    user: User
    role: str

    def actor(self, request: Request) -> Actor:
        return Actor(type="user", id=self.user.id, account_id=self.account_id,
                     ip=request.client.host if request.client else None,
                     user_agent=request.headers.get("user-agent"))


async def current_account(request: Request, db: DB, user: CurrentUser,
                          x_account_id: Annotated[str | None, Header()] = None) -> AccountContext:
    """Account comes from the X-Account-Id header or the token's acc claim.
    Membership is checked, then the transaction is scoped to that account for RLS.
    Nothing inside an account is reachable until the user has confirmed their email address."""
    if user.email_verified_at is None:
        raise EmailNotVerified("Confirm your email address to open your account.")
    raw = x_account_id or request.state.claims.get("acc")
    if not raw:
        raise Forbidden("No account selected.")
    account_id = uuid.UUID(raw)
    role = await db.scalar(select(Membership.role).where(
        Membership.account_id == account_id, Membership.user_id == user.id))
    if role is None:
        raise Forbidden("You are not a member of this account.")
    await set_tenant(db, account_id)
    request.state.account_id = account_id
    return AccountContext(account_id=account_id, user=user, role=role)


CurrentAccount = Annotated[AccountContext, Depends(current_account)]


def require_role(*roles: str) -> Callable[..., Coroutine[Any, Any, AccountContext]]:
    async def _check(ctx: CurrentAccount) -> AccountContext:
        if ctx.role not in roles:
            raise Forbidden("Your role does not allow this action.")
        return ctx
    return _check


async def require_platform_admin(user: CurrentUser) -> User:
    if not user.is_platform_admin:
        raise Forbidden("Platform admins only.")
    return user


@dataclass(frozen=True)
class AdminContext:
    user: User

    def actor(self, request: Request) -> Actor:
        return Actor(type="user", id=self.user.id, account_id=None,
                     ip=request.client.host if request.client else None,
                     user_agent=request.headers.get("user-agent"))


async def platform_admin(db: DB, user: CurrentUser) -> AdminContext:
    """A verified platform admin. Turns on the platform_admin RLS policy for this transaction only,
    so admin queries see every account; no other request ever sets it."""
    if not user.is_platform_admin:
        raise Forbidden("Platform admins only.")
    if user.email_verified_at is None:
        raise EmailNotVerified("Confirm your email address first.")
    await db.execute(text("select set_config('app.platform_admin', 'on', true)"))
    return AdminContext(user=user)


PlatformAdmin = Annotated[AdminContext, Depends(platform_admin)]
