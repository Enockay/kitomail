import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import IdMixin, TimestampMixin

ACCOUNT_STATUSES = ("trial", "active", "past_due", "restricted", "suspended", "closed")
ROLES = ("owner", "admin", "member", "billing")


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} in (" + ",".join(f"'{v}'" for v in values) + ")"


class Account(Base, IdMixin, TimestampMixin):
    """The tenant."""
    __tablename__ = "accounts"

    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(64), unique=True)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    plan_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("plans.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(16), default="trial")
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    country: Mapped[str | None] = mapped_column(String(2))
    currency: Mapped[str] = mapped_column(String(3), default="KES")
    billing_email: Mapped[str | None] = mapped_column(CITEXT)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Email API sending stopped by us (too many bounces or complaints). Staff resume it.
    api_paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    api_paused_reason: Mapped[str | None] = mapped_column(String(300))
    # Set by KitoMail staff to give one customer a different monthly Email API allowance than their plan's.
    api_monthly_limit: Mapped[int | None] = mapped_column(Integer)
    # Emails bought on top of the monthly allowance. They never expire and are used once the month's run out.
    api_credits: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    __table_args__ = (CheckConstraint(_in("status", ACCOUNT_STATUSES), name="status"),)


class Membership(Base, IdMixin):
    """Not under RLS: it is read before the tenant is known, to check access."""
    __tablename__ = "memberships"

    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("account_id", "user_id", name="account_user"),
        CheckConstraint(_in("role", ROLES), name="role"),
    )


class Invitation(Base, IdMixin):
    __tablename__ = "invitations"

    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    invited_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    email: Mapped[str] = mapped_column(CITEXT)
    role: Mapped[str] = mapped_column(String(10))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (CheckConstraint(_in("role", ROLES), name="role"),)
