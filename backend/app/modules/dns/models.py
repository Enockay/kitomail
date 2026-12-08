import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import AccountScopedMixin, IdMixin, TimestampMixin

PURPOSES = ("verify", "mx", "spf", "dkim", "dmarc", "autoconfig", "autodiscover", "srv_imaps",
            "srv_submission", "mta_sts", "tls_rpt", "relay_dkim", "relay_verify")
OBSERVED = ("unknown", "ok", "missing", "mismatch", "conflict")


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} in (" + ",".join(f"'{v}'" for v in values) + ")"


class DnsConnection(Base, IdMixin, AccountScopedMixin, TimestampMixin):
    """credentials_enc is never returned by any API (section 16)."""
    __tablename__ = "dns_connections"

    provider: Mapped[str] = mapped_column(String(16))
    label: Mapped[str] = mapped_column(String(80))
    credentials_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    status: Mapped[str] = mapped_column(String(10), default="pending")
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (
        CheckConstraint("provider in ('spaceship','cloudflare')", name="provider"),
        CheckConstraint("status in ('pending','ok','invalid','revoked')", name="status"),
    )


class DnsRecord(Base, IdMixin, AccountScopedMixin):
    """Desired state. Live state is observed, never stored as truth."""
    __tablename__ = "dns_records"

    domain_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("domains.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(16))
    type: Mapped[str] = mapped_column(String(8))
    host: Mapped[str] = mapped_column(String(253))
    value: Mapped[str] = mapped_column(Text)
    priority: Mapped[int | None] = mapped_column(Integer)
    weight: Mapped[int | None] = mapped_column(Integer)
    port: Mapped[int | None] = mapped_column(Integer)
    ttl: Mapped[int] = mapped_column(Integer, default=3600)
    managed: Mapped[bool] = mapped_column(default=True)
    observed_status: Mapped[str] = mapped_column(String(10), default="unknown")
    observed_value: Mapped[str | None] = mapped_column(Text)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        UniqueConstraint("domain_id", "purpose", "type", "host", name="slot"),
        CheckConstraint(_in("purpose", PURPOSES), name="purpose"),
        CheckConstraint(_in("observed_status", OBSERVED), name="observed_status"),
        Index("ix_dns_records_domain_observed", "domain_id", "observed_status"),
    )


class DnsChangePlan(Base, IdMixin, AccountScopedMixin):
    __tablename__ = "dns_change_plans"

    domain_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("domains.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column()
    status: Mapped[str] = mapped_column(String(10), default="draft")
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    approved_by: Mapped[uuid.UUID | None] = mapped_column()
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint(_in("status", ("draft", "approved", "applying", "applied", "failed", "cancelled")),
                        name="status"),
        # A domain never has two live plans (section 8.7).
        Index("uq_dns_change_plans_live", "domain_id", unique=True,
              postgresql_where=text("status in ('draft','approved','applying')")),
    )


class DnsCheck(Base, IdMixin, AccountScopedMixin):
    __tablename__ = "dns_checks"

    domain_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("domains.id", ondelete="CASCADE"), index=True)
    record_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("dns_records.id", ondelete="CASCADE"))
    resolver: Mapped[str] = mapped_column(String(32))
    result: Mapped[str] = mapped_column(String(10))
    observed: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
