"""Row level security helpers for migrations (section 9.4).

Usage inside an Alembic upgrade():
    from app.db.rls import enable_rls
    enable_rls(op, "domains")
"""

POLICY = "tenant_isolation"
# NULLIF: after a transaction that set app.account_id ends, a pooled connection keeps the setting as an empty
# string, not NULL, and ''::uuid fails. Empty must mean "no tenant", which matches no rows.
TENANT_MATCH = "account_id = NULLIF(current_setting('app.account_id', true), '')::uuid"


def enable_rls(op, table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {POLICY} ON {table} "
        f"USING ({TENANT_MATCH}) WITH CHECK ({TENANT_MATCH})"
    )


def disable_rls(op, table: str) -> None:
    op.execute(f"DROP POLICY IF EXISTS {POLICY} ON {table}")
    op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")


# A second, permissive policy: platform admins see every tenant. Only core.deps.platform_admin sets
# app.platform_admin, after checking the user is one, and only for that one transaction.
ADMIN_POLICY = "platform_admin"


def enable_admin_policy(op, table: str) -> None:
    op.execute(
        f"CREATE POLICY {ADMIN_POLICY} ON {table} "
        "USING (current_setting('app.platform_admin', true) = 'on') "
        "WITH CHECK (current_setting('app.platform_admin', true) = 'on')"
    )


def disable_admin_policy(op, table: str) -> None:
    op.execute(f"DROP POLICY IF EXISTS {ADMIN_POLICY} ON {table}")


# Tables with account_id that get the tenant_isolation policy in migrations.
TENANT_TABLES = ["subscriptions", "dns_connections", "domains", "dns_records", "dns_change_plans", "dns_checks",
                 "mailboxes", "device_setup_links", "device_enrollments", "payments"]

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

# Public endpoints (autoconfig, autodiscover, tls-ask, magic setup links) run before any tenant is known.
# These functions answer narrow questions without exposing rows; the setup link one returns only the
# account id, after which the request is scoped to that tenant and RLS applies as usual.
PUBLIC_LOOKUP_SQL = """
CREATE OR REPLACE FUNCTION platform_domain_active(p_name citext) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT EXISTS (SELECT 1 FROM domains WHERE name = p_name AND deleted_at IS NULL
                 AND status IN ('active', 'degraded'))
$$;
REVOKE ALL ON FUNCTION platform_domain_active(citext) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION platform_domain_active(citext) TO kito_app;

CREATE OR REPLACE FUNCTION setup_link_account(p_token_hash text) RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT account_id FROM device_setup_links WHERE token_hash = p_token_hash AND revoked_at IS NULL
$$;
REVOKE ALL ON FUNCTION setup_link_account(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION setup_link_account(text) TO kito_app;
"""
