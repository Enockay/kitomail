"""tenant policies: treat an empty app.account_id as no tenant

A pooled connection that once ran a tenant-scoped transaction keeps app.account_id as '' afterwards, and
''::uuid raised an error in any query that did not set the tenant first (the admin area).

Revision ID: e4b9d2a7c815
Revises: d7a2c5e91b34
Create Date: 2026-12-11 16:00:00
"""
from collections.abc import Sequence

from alembic import op

from app.db.rls import POLICY, TENANT_MATCH, TENANT_TABLES

revision: str = "e4b9d2a7c815"
down_revision: str | None = "d7a2c5e91b34"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_MATCH = "account_id = current_setting('app.account_id', true)::uuid"


def _replace(match: str) -> None:
    for table in TENANT_TABLES:
        op.execute(f"ALTER POLICY {POLICY} ON {table} USING ({match}) WITH CHECK ({match})")


def upgrade() -> None:
    _replace(TENANT_MATCH)


def downgrade() -> None:
    _replace(OLD_MATCH)
