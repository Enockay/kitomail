"""Email API: keys customers' apps use to send through their own domains, and every message sent that way."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, CITEXT, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import AccountScopedMixin, IdMixin

# scheduled: waiting for its send_at; canceled: a scheduled email called off before it went.
MESSAGE_STATUSES = ("scheduled", "queued", "sent", "failed", "canceled")
# What happened to one recipient after our mail server took the message.
EVENT_TYPES = ("delivered", "bounced", "deferred", "complained", "suppressed")
SUPPRESSION_REASONS = ("bounce", "complaint", "manual")
WEBHOOK_EVENTS = ("email.sent", "email.delivered", "email.bounced", "email.complained", "email.failed")


class ApiKey(Base, IdMixin):
    """Only a hash is stored; the full key is shown once when it is created. (Table from the initial schema.)"""
    __tablename__ = "api_keys"

    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    prefix: Mapped[str] = mapped_column(String(16))           # shown in lists: km_live_ab12
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    domain_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("domains.id", ondelete="CASCADE"))
    created_by: Mapped[uuid.UUID | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_used_ip: Mapped[str | None] = mapped_column(String(45))
    # Networks (CIDR) allowed to use the key. Empty: nobody, until the owner adds one.
    allowed_ips: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, server_default="{}")
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    scopes: Mapped[list[str]] = mapped_column(ARRAY(Text), default=lambda: ["emails:send"])
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ApiMessage(Base, IdMixin, AccountScopedMixin):
    """One email sent through the API. The body is kept only until it is handed to the mail server."""
    __tablename__ = "api_messages"

    api_key_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("api_keys.id", ondelete="SET NULL"))
    domain_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("domains.id", ondelete="CASCADE"))
    from_email: Mapped[str] = mapped_column(CITEXT)
    from_name: Mapped[str | None] = mapped_column(String(200))
    to: Mapped[list[str]] = mapped_column(JSONB, default=list)
    cc: Mapped[list[str]] = mapped_column(JSONB, default=list)
    bcc: Mapped[list[str]] = mapped_column(JSONB, default=list)
    reply_to: Mapped[str | None] = mapped_column(CITEXT)
    subject: Mapped[str] = mapped_column(String(998))
    tags: Mapped[list[str]] = mapped_column(JSONB, default=list)
    recipients: Mapped[int] = mapped_column(Integer)          # to + cc + bcc; what the daily limit counts
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    content: Mapped[dict[str, Any] | None] = mapped_column(JSONB)  # html, text, headers, attachments
    status: Mapped[str] = mapped_column(String(10), default="queued")
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))   # send_at, when asked for
    template: Mapped[str | None] = mapped_column(String(80))                          # name of the template used
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    queue_id: Mapped[str | None] = mapped_column(String(40))  # Postfix's id, to follow delivery later
    idempotency_key: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Per-recipient outcomes, counted as reports come back (details in api_events).
    delivered: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    bounced: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    complained: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Recipients left out because they are on the account's suppression list.
    suppressed: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    # Bought emails this one used (beyond the month's allowance); given back if it fails or is canceled.
    credits_used: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    __table_args__ = (
        CheckConstraint("status in ('scheduled','queued','sent','failed','canceled')", name="status"),
        Index("uq_api_messages_idempotency", "account_id", "idempotency_key", unique=True,
              postgresql_where="idempotency_key IS NOT NULL"),
        Index("ix_api_messages_account_created", "account_id", "created_at"),
        Index("ix_api_messages_due", "scheduled_at", postgresql_where="status = 'scheduled'"),
    )


class ApiEvent(Base, IdMixin, AccountScopedMixin):
    """One thing that happened to one recipient: delivered, bounced, complained, deferred or suppressed."""
    __tablename__ = "api_events"

    message_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("api_messages.id", ondelete="CASCADE"), index=True)
    recipient: Mapped[str] = mapped_column(CITEXT)
    type: Mapped[str] = mapped_column(String(12))
    status_code: Mapped[str | None] = mapped_column(String(16))     # enhanced status, e.g. 5.1.1
    detail: Mapped[str | None] = mapped_column(Text)                # the receiving server's words
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint("type in ('delivered','bounced','deferred','complained','suppressed')", name="type"),
        Index("ix_api_events_account_created", "account_id", "created_at"),
    )


class ApiSuppression(Base, IdMixin, AccountScopedMixin):
    """Addresses this account's API mail skips: hard bounces, complaints, and ones added by hand."""
    __tablename__ = "api_suppressions"

    email: Mapped[str] = mapped_column(CITEXT)
    reason: Mapped[str] = mapped_column(String(10))
    detail: Mapped[str | None] = mapped_column(Text)
    message_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("api_messages.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint("reason in ('bounce','complaint','manual')", name="reason"),
        Index("uq_api_suppressions_email", "account_id", "email", unique=True),
    )


class ApiWebhook(Base, IdMixin, AccountScopedMixin):
    """An HTTPS endpoint of the customer's that we POST signed events to."""
    __tablename__ = "api_webhooks"

    url: Mapped[str] = mapped_column(String(500))
    secret: Mapped[str] = mapped_column(String(80))                 # whsec_...; signs every delivery
    events: Mapped[list[str]] = mapped_column(ARRAY(Text))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    last_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failures: Mapped[int] = mapped_column(Integer, default=0, server_default="0")   # in a row


class ApiTemplate(Base, IdMixin, AccountScopedMixin):
    """A saved subject and body with {{ placeholders }}, sent by name (see templating.py)."""
    __tablename__ = "api_templates"

    name: Mapped[str] = mapped_column(String(80))                   # order-confirmation; what the API sends by
    description: Mapped[str | None] = mapped_column(String(300))
    subject: Mapped[str] = mapped_column(String(998))
    html: Mapped[str | None] = mapped_column(Text)
    text: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                 onupdate=func.now())

    __table_args__ = (Index("uq_api_templates_name", "account_id", "name", unique=True),)
