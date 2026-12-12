"""Email API allowance per month instead of per day, and emails customers can buy when it runs out.

Plans include API emails each calendar month (UTC). Accounts hold a balance of bought emails (api_credits) that
never expires and is used once the month's included emails are gone; each email records how many it took from
that balance so a failure or a cancel can give them back. A payment is either months of a plan or emails.

Revision ID: b3d7e9f1a2c4
Revises: a91e3c5f7b20
Create Date: 2026-12-18
"""
import sqlalchemy as sa
from alembic import op

revision = "b3d7e9f1a2c4"
down_revision = "a91e3c5f7b20"
branch_labels = None
depends_on = None

MONTHLY = {"trial": 1000, "starter": 5000, "business": 20000, "reseller": 50000}


def upgrade() -> None:
    op.alter_column("plans", "api_emails_per_day", new_column_name="api_emails_per_month",
                    server_default="1000")
    for code, n in MONTHLY.items():
        op.execute(sa.text("UPDATE plans SET api_emails_per_month = :n WHERE code = :code").bindparams(n=n, code=code))

    op.alter_column("accounts", "api_daily_limit", new_column_name="api_monthly_limit")
    op.execute("ALTER TABLE accounts RENAME CONSTRAINT ck_accounts_api_daily_limit TO ck_accounts_api_monthly_limit")
    op.add_column("accounts", sa.Column("api_credits", sa.Integer(), nullable=False, server_default="0"))
    op.create_check_constraint(op.f("ck_accounts_api_credits"), "accounts", "api_credits >= 0")

    op.add_column("api_messages", sa.Column("credits_used", sa.Integer(), nullable=False, server_default="0"))

    op.add_column("payments", sa.Column("kind", sa.String(16), nullable=False, server_default="plan"))
    op.add_column("payments", sa.Column("api_emails", sa.Integer()))
    op.create_check_constraint(op.f("ck_payments_kind"), "payments",
                               "kind in ('plan','api_emails') AND (kind = 'plan' OR api_emails > 0)")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_payments_kind"), "payments", type_="check")
    op.drop_column("payments", "api_emails")
    op.drop_column("payments", "kind")
    op.drop_column("api_messages", "credits_used")
    op.drop_constraint(op.f("ck_accounts_api_credits"), "accounts", type_="check")
    op.drop_column("accounts", "api_credits")
    op.execute("ALTER TABLE accounts RENAME CONSTRAINT ck_accounts_api_monthly_limit TO ck_accounts_api_daily_limit")
    op.alter_column("accounts", "api_monthly_limit", new_column_name="api_daily_limit")
    op.execute("UPDATE plans SET api_emails_per_month = 1000")
    op.alter_column("plans", "api_emails_per_month", new_column_name="api_emails_per_day", server_default="1000")
