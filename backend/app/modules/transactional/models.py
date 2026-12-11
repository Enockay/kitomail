"""Email API: keys customers' apps use to send through their own domains, and every message sent that way."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, CITEXT, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import AccountScopedMixin, IdMixin

MESSAGE_STATUSES = ("queued", "sent", "failed")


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
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    queue_id: Mapped[str | None] = mapped_column(String(40))  # Postfix's id, to follow delivery later
    idempotency_key: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("status in ('queued','sent','failed')", name="status"),
        Index("uq_api_messages_idempotency", "account_id", "idempotency_key", unique=True,
              postgresql_where="idempotency_key IS NOT NULL"),
        Index("ix_api_messages_account_created", "account_id", "created_at"),
    )
