"""Row level security helpers for migrations (section 9.4).

Usage inside an Alembic upgrade():
    from app.db.rls import enable_rls
    enable_rls(op, "domains")
"""

POLICY = "tenant_isolation"


def enable_rls(op, table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {POLICY} ON {table} "
        "USING (account_id = current_setting('app.account_id', true)::uuid) "
        "WITH CHECK (account_id = current_setting('app.account_id', true)::uuid)"
    )


def disable_rls(op, table: str) -> None:
    op.execute(f"DROP POLICY IF EXISTS {POLICY} ON {table}")
    op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
