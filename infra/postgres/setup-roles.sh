#!/bin/sh
# Production version of init.sh for a Coolify-managed Postgres, where init scripts do not run.
# Creates the platform roles inside the existing database (section 9.2):
#   the database owner (Coolify's POSTGRES_USER) runs migrations,
#   kito_app is used by the API and is subject to row level security,
#   kito_worker is used by Celery workers and bypasses row level security.
# Safe to run more than once; it also resets the two passwords to the given values.
#
# Usage (on the server):
#   KITO_APP_PASSWORD=... KITO_WORKER_PASSWORD=... sh setup-roles.sh <postgres-container>
set -eu

PG_CONTAINER="$1"
: "${KITO_APP_PASSWORD:?set KITO_APP_PASSWORD}"
: "${KITO_WORKER_PASSWORD:?set KITO_WORKER_PASSWORD}"

docker exec -i "$PG_CONTAINER" sh -c 'psql -v ON_ERROR_STOP=1 -q -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
    -v owner="$POSTGRES_USER" -v db="$POSTGRES_DB" -v app_pw="$0" -v worker_pw="$1"' \
    "$KITO_APP_PASSWORD" "$KITO_WORKER_PASSWORD" <<'SQL'
CREATE EXTENSION IF NOT EXISTS citext;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

SELECT NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kito_app') AS need_app \gset
\if :need_app
CREATE ROLE kito_app LOGIN NOBYPASSRLS;
\endif
SELECT NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kito_worker') AS need_worker \gset
\if :need_worker
CREATE ROLE kito_worker LOGIN BYPASSRLS;
\endif
ALTER ROLE kito_app PASSWORD :'app_pw';
ALTER ROLE kito_worker PASSWORD :'worker_pw';

GRANT CONNECT ON DATABASE :"db" TO kito_app, kito_worker;
GRANT USAGE ON SCHEMA public TO kito_app, kito_worker;

-- Tables and sequences created later by migrations (as the owner) are granted automatically.
ALTER DEFAULT PRIVILEGES FOR ROLE :"owner" IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO kito_app, kito_worker;
ALTER DEFAULT PRIVILEGES FOR ROLE :"owner" IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO kito_app, kito_worker;
SQL

echo "Roles kito_app and kito_worker are ready."
