"""Email API: IP allowlists on API keys; trial accounts get the full 1,000 emails a day.

Revision ID: c3e8a1f5d702
Revises: b6d1f4a8c923
Create Date: 2026-12-13
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "c3e8a1f5d702"
down_revision = "b6d1f4a8c923"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("api_keys", sa.Column("allowed_ips", postgresql.ARRAY(sa.Text()), nullable=False,
                                        server_default="{}"))
    op.add_column("api_keys", sa.Column("last_used_ip", sa.String(45)))
    op.execute("UPDATE plans SET api_emails_per_day = 1000 WHERE code = 'trial'")


def downgrade() -> None:
    op.execute("UPDATE plans SET api_emails_per_day = 100 WHERE code = 'trial'")
    op.drop_column("api_keys", "last_used_ip")
    op.drop_column("api_keys", "allowed_ips")
