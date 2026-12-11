"""platform admin RLS policy on tenant tables

Revision ID: c3e8b14f2a60
Revises: a51c9e0d3f72
Create Date: 2026-12-11 10:00:00
"""
from collections.abc import Sequence

from alembic import op

from app.db.rls import TENANT_TABLES, disable_admin_policy, enable_admin_policy

revision: str = "c3e8b14f2a60"
down_revision: str | None = "a51c9e0d3f72"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for table in TENANT_TABLES:
        enable_admin_policy(op, table)


def downgrade() -> None:
    for table in TENANT_TABLES:
        disable_admin_policy(op, table)
