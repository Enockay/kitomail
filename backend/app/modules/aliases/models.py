"""Aliases: an address on a customer's domain with no mailbox of its own, whose mail goes to one or more other
addresses (sales@ -> jane@ and tom@). The mail engine holds the live copy (mail.aliases)."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import CITEXT, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import AccountScopedMixin, IdMixin, TimestampMixin

STATUSES = ("provisioning", "active", "error", "deleting")


class Alias(Base, IdMixin, AccountScopedMixin, TimestampMixin):
    __tablename__ = "aliases"

    domain_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("domains.id", ondelete="RESTRICT"), index=True)
    mail_server_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("mail_servers.id", ondelete="RESTRICT"))
    local_part: Mapped[str] = mapped_column(CITEXT)
    address: Mapped[str] = mapped_column(CITEXT, unique=True)
    destinations: Mapped[list[str]] = mapped_column(JSONB, default=list)
    description: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(16), default="provisioning")
    engine_ref: Mapped[str | None] = mapped_column(String(255))
    error: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column()
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("domain_id", "local_part", name="domain_local"),
        CheckConstraint("status in (" + ",".join(f"'{s}'" for s in STATUSES) + ")", name="status"),
        Index("ix_aliases_account_status", "account_id", "status"),
    )
