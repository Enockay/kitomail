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


# Tables with account_id that get the tenant_isolation policy in migrations.
TENANT_TABLES = ["subscriptions", "dns_connections", "domains", "dns_records", "dns_change_plans", "dns_checks",
                 "mailboxes"]

# RLS hides other tenants' domains, but a new domain must be unique platform wide.
# This function answers only "does the name exist", without exposing any row.
PLATFORM_DOMAIN_EXISTS_SQL = """
CREATE OR REPLACE FUNCTION platform_domain_exists(p_name citext) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT EXISTS (SELECT 1 FROM domains WHERE name = p_name AND deleted_at IS NULL)
$$;
REVOKE ALL ON FUNCTION platform_domain_exists(citext) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION platform_domain_exists(citext) TO kito_app;
"""
