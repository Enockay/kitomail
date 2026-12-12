import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String, Text
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import AccountScopedMixin, IdMixin, TimestampMixin

KINDS = ("question", "idea")
STATUSES = ("open", "closed")


class SupportRequest(Base, IdMixin, AccountScopedMixin, TimestampMixin):
    """A message to KitoMail from the dashboard's Support button: a question, or an idea for the product."""
    __tablename__ = "support_requests"

    user_id: Mapped[uuid.UUID | None] = mapped_column()
    user_email: Mapped[str] = mapped_column(CITEXT)
    user_name: Mapped[str | None] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(10))
    topic: Mapped[str] = mapped_column(String(32))
    subject: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    page: Mapped[str | None] = mapped_column(String(300))     # where in the dashboard they asked from
    status: Mapped[str] = mapped_column(String(8), default="open", server_default="open")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by: Mapped[uuid.UUID | None] = mapped_column()

    __table_args__ = (
        CheckConstraint("kind in ('question','idea')", name="kind"),
        CheckConstraint("status in ('open','closed')", name="status"),
    )

    @property
    def number(self) -> str:
        """A short reference customers and staff can quote: KM-1A2B3C."""
        return "KM-" + self.id.hex[-6:].upper()
