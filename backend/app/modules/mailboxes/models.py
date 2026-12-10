import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import AccountScopedMixin, IdMixin, TimestampMixin

STATUSES = ("provisioning", "active", "suspended", "disabled", "deleting", "error")


class Mailbox(Base, IdMixin, AccountScopedMixin, TimestampMixin):
    __tablename__ = "mailboxes"

    domain_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("domains.id", ondelete="RESTRICT"), index=True)
    mail_server_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("mail_servers.id", ondelete="RESTRICT"))
    local_part: Mapped[str] = mapped_column(CITEXT)
    address: Mapped[str] = mapped_column(CITEXT, unique=True)
    display_name: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(16), default="provisioning")
    # What the engine should be in once a pending change lands: active or suspended.
    desired_state: Mapped[str] = mapped_column(String(10), default="active")
    quota_mb: Mapped[int] = mapped_column(Integer, default=1024)
    used_mb: Mapped[int] = mapped_column(Integer, default=0)
    last_usage_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    engine_ref: Mapped[str | None] = mapped_column(String(255))
    error: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    purge_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Outbound sending paused by the abuse limits (receiving still works). Cleared by the owner.
    sending_paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sending_paused_reason: Mapped[str | None] = mapped_column(String(200))

    __table_args__ = (
        UniqueConstraint("domain_id", "local_part", name="domain_local"),
        CheckConstraint("status in (" + ",".join(f"'{s}'" for s in STATUSES) + ")", name="status"),
        CheckConstraint("desired_state in ('active','suspended')", name="desired_state"),
        CheckConstraint("quota_mb > 0", name="quota_positive"),
        Index("ix_mailboxes_account_status", "account_id", "status"),
    )
