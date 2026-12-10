"""pause outbound sending per mailbox

Revision ID: 7d3a1f5c2b8e
Revises: 4b7e2c91d0aa
Create Date: 2026-12-10 20:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7d3a1f5c2b8e"
down_revision: str | None = "4b7e2c91d0aa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("mailboxes", sa.Column("sending_paused_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("mailboxes", sa.Column("sending_paused_reason", sa.String(200), nullable=True))


def downgrade() -> None:
    op.drop_column("mailboxes", "sending_paused_reason")
    op.drop_column("mailboxes", "sending_paused_at")
