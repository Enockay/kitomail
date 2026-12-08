import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import AccountScopedMixin, IdMixin, TimestampMixin

DOMAIN_STATUSES = ("pending", "awaiting_dns", "verifying", "active", "degraded", "suspended", "deleting", "error")
HEALTH = ("unknown", "healthy", "degraded", "broken")


class Domain(Base, IdMixin, AccountScopedMixin, TimestampMixin):
    __tablename__ = "domains"

    name: Mapped[str] = mapped_column(CITEXT, unique=True)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    dns_mode: Mapped[str] = mapped_column(String(8), default="manual")
    dns_connection_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dns_connections.id", ondelete="SET NULL"))
    verification_token: Mapped[str] = mapped_column(String(64))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dkim_selector: Mapped[str | None] = mapped_column(String(32))
    dkim_algo: Mapped[str | None] = mapped_column(String(16))
    dkim_public_key: Mapped[str | None] = mapped_column(Text)
    dkim_rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    relay_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    relay_config_id: Mapped[uuid.UUID | None] = mapped_column()
    mail_server_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("mail_servers.id", ondelete="RESTRICT"))
    health: Mapped[str] = mapped_column(String(10), default="unknown")
    last_dns_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suspended_reason: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("status in (" + ",".join(f"'{s}'" for s in DOMAIN_STATUSES) + ")", name="status"),
        CheckConstraint("health in (" + ",".join(f"'{s}'" for s in HEALTH) + ")", name="health"),
        CheckConstraint("dns_mode in ('auto','manual')", name="dns_mode"),
        CheckConstraint("dns_mode = 'manual' or dns_connection_id is not null", name="auto_needs_connection"),
        Index("ix_domains_account_status", "account_id", "status"),
    )
