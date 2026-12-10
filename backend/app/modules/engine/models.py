from sqlalchemy import Boolean, CheckConstraint, Integer, LargeBinary, String, Text
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import IdMixin, TimestampMixin


class MailServer(Base, IdMixin, TimestampMixin):
    """Platform table (no RLS). Lets mailboxes spread over several nodes later."""
    __tablename__ = "mail_servers"

    name: Mapped[str] = mapped_column(String(64))
    hostname: Mapped[str] = mapped_column(String(253))
    public_ip: Mapped[str | None] = mapped_column(INET)
    ptr_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    engine_kind: Mapped[str] = mapped_column(String(16))
    admin_url: Mapped[str | None] = mapped_column(Text)
    admin_secret_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    status: Mapped[str] = mapped_column(String(16), default="active")
    capacity_mailboxes: Mapped[int] = mapped_column(Integer, default=5000)

    __table_args__ = (
        CheckConstraint("engine_kind in ('fake','postfix','stalwart','mailcow')", name="engine_kind"),
        CheckConstraint("status in ('active','draining','maintenance')", name="status"),
    )
