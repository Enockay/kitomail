import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import AccountScopedMixin, IdMixin, TimestampMixin


class Plan(Base, IdMixin, TimestampMixin):
    __tablename__ = "plans"

    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(64))
    price_usd_cents: Mapped[int] = mapped_column(Integer, default=0)
    price_kes_cents: Mapped[int] = mapped_column(Integer, default=0)
    max_domains: Mapped[int] = mapped_column(Integer)
    max_mailboxes: Mapped[int] = mapped_column(Integer)
    max_aliases: Mapped[int] = mapped_column(Integer)
    storage_mb_per_mailbox: Mapped[int] = mapped_column(Integer)
    outbound_per_day_per_mailbox: Mapped[int] = mapped_column(Integer)
    api_emails_per_month: Mapped[int] = mapped_column(Integer, default=1000, server_default="1000")  # Email API
    relay_included: Mapped[bool] = mapped_column(Boolean, default=True)
    features: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Subscription(Base, IdMixin, AccountScopedMixin, TimestampMixin):
    __tablename__ = "subscriptions"

    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plans.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(16))
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False)
    provider: Mapped[str] = mapped_column(String(16), default="manual")
    provider_customer_ref: Mapped[str | None] = mapped_column(String(120))
    provider_sub_ref: Mapped[str | None] = mapped_column(String(120))

    __table_args__ = (
        CheckConstraint("status in ('trialing','active','past_due','canceled')", name="status"),
        CheckConstraint("provider in ('paystack','mpesa','manual')", name="provider"),
    )


PAYMENT_STATUSES = ("pending", "success", "failed", "abandoned")


class Payment(Base, IdMixin, AccountScopedMixin, TimestampMixin):
    """One checkout: whole months of a plan (kind "plan"), or Email API emails (kind "api_emails"). For emails,
    plan_id is the plan the account was on and months is 1; neither means anything there."""
    __tablename__ = "payments"

    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plans.id", ondelete="RESTRICT"))
    months: Mapped[int] = mapped_column(Integer)
    amount_cents: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="KES")
    provider: Mapped[str] = mapped_column(String(16), default="paystack")
    reference: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    channel: Mapped[str | None] = mapped_column(String(32))   # card, mobile_money ...
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # paid up to, once applied
    created_by: Mapped[uuid.UUID | None] = mapped_column()
    error: Mapped[str | None] = mapped_column(String(300))
    kind: Mapped[str] = mapped_column(String(16), default="plan", server_default="plan")
    api_emails: Mapped[int | None] = mapped_column(Integer)   # emails bought, for kind "api_emails"

    __table_args__ = (
        CheckConstraint("status in (" + ",".join(f"'{s}'" for s in PAYMENT_STATUSES) + ")", name="status"),
        CheckConstraint("months between 1 and 24", name="months"),
        CheckConstraint("kind in ('plan','api_emails') AND (kind = 'plan' OR api_emails > 0)", name="kind"),
    )
