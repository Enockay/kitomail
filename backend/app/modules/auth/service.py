"""Auth service (section 12.1, 14, 16).

Refresh tokens rotate on every use. Presenting a token that was already rotated or revoked
is treated as theft: the whole family is revoked and the user must sign in again.
"""

import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.errors import AppError, Conflict, Unauthorized
from app.core.security import create_access_token, hash_password, hash_token, needs_rehash, new_token, verify_password
from app.core.time import utcnow
from app.modules.accounts import service as accounts
from app.modules.audit.service import Actor, record
from app.modules.outbox.service import publish

from . import events
from .models import OneTimeToken, RefreshToken, User
from .schemas import RegisterIn

# Verifying against a real hash when the user does not exist keeps login timing uniform.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


@dataclass
class Session:
    user: User
    account_id: uuid.UUID | None
    access_token: str
    refresh_token: str


@dataclass(frozen=True)
class ClientInfo:
    ip: str | None
    user_agent: str | None


async def _issue(db: AsyncSession, user: User, client: ClientInfo, family_id: uuid.UUID | None = None,
                 account_id: uuid.UUID | None = None) -> Session:
    raw = new_token(48)
    db.add(RefreshToken(user_id=user.id, token_hash=hash_token(raw), family_id=family_id or uuid.uuid4(),
                        user_agent=(client.user_agent or "")[:400], ip=client.ip,
                        expires_at=utcnow() + timedelta(days=settings.refresh_token_days)))
    if account_id is None:
        account_id = await accounts.default_account_id(db, user.id)
    return Session(user, account_id, create_access_token(user.id, account_id), raw)


async def register(db: AsyncSession, data: RegisterIn, client: ClientInfo) -> Session:
    if await db.scalar(select(User.id).where(User.email == data.email)):
        raise Conflict("An account with this email already exists. Try signing in.")
    user = User(email=data.email, password_hash=hash_password(data.password), full_name=data.full_name)
    db.add(user)
    await db.flush()
    account = await accounts.create_account(
        db, owner_id=user.id, name=data.account_name or data.full_name,
        billing_email=data.email, country=data.country)
    await publish(db, events.USER_REGISTERED, "user", user.id, {"user_id": str(user.id)})
    actor = Actor("user", user.id, account.id, client.ip, client.user_agent)
    await record(db, actor, "user.register", "user", user.id)
    user.last_login_at = utcnow()
    return await _issue(db, user, client, account_id=account.id)


async def login(db: AsyncSession, email: str, password: str, client: ClientInfo) -> Session:
    user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        verify_password(_DUMMY_HASH, password)
        raise Unauthorized("Email or password is incorrect.")
    if not verify_password(user.password_hash, password):
        await record(db, Actor("user", user.id, None, client.ip, client.user_agent), "user.login_failed")
        raise Unauthorized("Email or password is incorrect.")
    if not user.is_active:
        raise Unauthorized("This user is disabled.")
    if user.totp_enabled:
        # TOTP challenge flow is added with /auth/totp/* (section 14).
        raise AppError("Two factor sign in is not available yet.")
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    user.last_login_at = utcnow()
    await record(db, Actor("user", user.id, None, client.ip, client.user_agent), "user.login")
    return await _issue(db, user, client)


async def refresh(db: AsyncSession, raw: str | None, client: ClientInfo) -> Session:
    if not raw:
        raise Unauthorized("Sign in to continue.")
    tok = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw))
                          .with_for_update())
    if tok is None:
        raise Unauthorized("Sign in to continue.")
    if tok.revoked_at is not None:
        await _revoke_family(db, tok.family_id)
        await record(db, Actor("user", tok.user_id, None, client.ip, client.user_agent),
                     "user.refresh_reuse_detected", meta={"family_id": str(tok.family_id)})
        raise Unauthorized("Your session was ended for safety. Please sign in again.")
    if tok.expires_at <= utcnow():
        raise Unauthorized("Your session has expired. Please sign in again.")
    user = await db.get(User, tok.user_id)
    if user is None or not user.is_active:
        raise Unauthorized("This user is not active.")
    tok.revoked_at = utcnow()
    return await _issue(db, user, client, family_id=tok.family_id)


async def _revoke_family(db: AsyncSession, family_id: uuid.UUID) -> None:
    await db.execute(update(RefreshToken).where(RefreshToken.family_id == family_id,
                                                RefreshToken.revoked_at.is_(None))
                     .values(revoked_at=utcnow()))


async def logout(db: AsyncSession, raw: str | None) -> None:
    if not raw:
        return
    tok = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)))
    if tok:
        await _revoke_family(db, tok.family_id)


async def _consume(db: AsyncSession, raw: str, *purposes: str) -> OneTimeToken:
    tok = await db.scalar(select(OneTimeToken).where(OneTimeToken.token_hash == hash_token(raw),
                                                     OneTimeToken.purpose.in_(purposes)).with_for_update())
    if tok is None or tok.used_at is not None or tok.expires_at <= utcnow():
        raise AppError("This link is invalid or has expired. Request a new one.")
    tok.used_at = utcnow()
    return tok


async def verify_email(db: AsyncSession, raw: str) -> None:
    tok = await _consume(db, raw, "verify_email")
    user = await db.get(User, tok.user_id)
    if user and user.email_verified_at is None:
        user.email_verified_at = utcnow()
        await record(db, Actor("user", user.id), "user.email_verified")


async def resend_verification(db: AsyncSession, user: User) -> None:
    if user.email_verified_at is None:
        await publish(db, events.USER_REGISTERED, "user", user.id, {"user_id": str(user.id)})


async def request_reset(db: AsyncSession, email: str) -> None:
    """Always succeeds from the caller's point of view, so it cannot be used to probe emails."""
    user = await db.scalar(select(User).where(User.email == email, User.is_active.is_(True)))
    if user:
        await publish(db, events.USER_RESET_REQUESTED, "user", user.id, {"user_id": str(user.id)})


async def reset_password(db: AsyncSession, raw: str, new_password: str, client: ClientInfo) -> None:
    tok = await _consume(db, raw, "reset_password", "invite")
    user = await db.get(User, tok.user_id)
    if user is None:
        raise AppError("This link is invalid or has expired. Request a new one.")
    user.password_hash = hash_password(new_password)
    if tok.purpose == "invite" and user.email_verified_at is None:
        user.email_verified_at = utcnow()   # the link reached their inbox, which proves the address
    await db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id,
                                                RefreshToken.revoked_at.is_(None))
                     .values(revoked_at=utcnow()))
    await record(db, Actor("user", user.id, None, client.ip, client.user_agent), "user.password_reset")
