"""payments (Paystack checkouts) and placeholder plan prices

Revision ID: a51c9e0d3f72
Revises: 7d3a1f5c2b8e
Create Date: 2026-12-10 21:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.db.rls import disable_rls, enable_rls

revision: str = "a51c9e0d3f72"
down_revision: str | None = "7d3a1f5c2b8e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Placeholder monthly prices in KES cents, only where no price was set yet. Change with scripts.set_plan_price.
PRICES = {"starter": 100000, "business": 300000, "reseller": 1000000}


def upgrade() -> None:
    op.create_table(
        "payments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("account_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("accounts.id", ondelete="RESTRICT", name="fk_payments_account_id_accounts"),
                  nullable=False),
        sa.Column("plan_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("plans.id", ondelete="RESTRICT", name="fk_payments_plan_id_plans"), nullable=False),
        sa.Column("months", sa.Integer, nullable=False),
        sa.Column("amount_cents", sa.Integer, nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("provider", sa.String(16), nullable=False),
        sa.Column("reference", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("channel", sa.String(32)),
        sa.Column("paid_at", sa.DateTime(timezone=True)),
        sa.Column("period_end", sa.DateTime(timezone=True)),
        sa.Column("created_by", postgresql.UUID(as_uuid=True)),
        sa.Column("error", sa.String(300)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status in ('pending','success','failed','abandoned')", name="ck_payments_status"),
        sa.CheckConstraint("months between 1 and 24", name="ck_payments_months"),
        sa.UniqueConstraint("reference", name="uq_payments_reference"),
    )
    op.create_index("ix_payments_account_id", "payments", ["account_id"])
    enable_rls(op, "payments")
    for code, cents in PRICES.items():
        op.execute(sa.text("UPDATE plans SET price_kes_cents = :c WHERE code = :code AND price_kes_cents = 0")
                   .bindparams(c=cents, code=code))


def downgrade() -> None:
    disable_rls(op, "payments")
    op.drop_index("ix_payments_account_id", table_name="payments")
    op.drop_table("payments")
