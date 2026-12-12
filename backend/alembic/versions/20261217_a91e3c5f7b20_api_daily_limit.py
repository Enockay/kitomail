"""A per-account Email API daily limit that KitoMail staff can set above (or below) the plan's.

Revision ID: a91e3c5f7b20
Revises: f2c8d1e6a304
Create Date: 2026-12-17
"""
import sqlalchemy as sa
from alembic import op

revision = "a91e3c5f7b20"
down_revision = "f2c8d1e6a304"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("accounts", sa.Column("api_daily_limit", sa.Integer()))
    op.create_check_constraint(op.f("ck_accounts_api_daily_limit"), "accounts",
                               "api_daily_limit IS NULL OR api_daily_limit >= 0")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_accounts_api_daily_limit"), "accounts", type_="check")
    op.drop_column("accounts", "api_daily_limit")
