#!/bin/bash
# Runs once when the database volume is first created (section 9.2).
# kito_owner (POSTGRES_USER) owns the schema and runs migrations.
# kito_app is used by the API and is subject to row level security.
# kito_worker is used by Celery workers and admin jobs and bypasses RLS.
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-SQL
  CREATE EXTENSION IF NOT EXISTS citext;
  CREATE EXTENSION IF NOT EXISTS pgcrypto;

  CREATE ROLE kito_app    LOGIN PASSWORD '${KITO_APP_PASSWORD}'    NOBYPASSRLS;
  CREATE ROLE kito_worker LOGIN PASSWORD '${KITO_WORKER_PASSWORD}' BYPASSRLS;

  GRANT CONNECT ON DATABASE ${POSTGRES_DB} TO kito_app, kito_worker;
  GRANT USAGE ON SCHEMA public TO kito_app, kito_worker;

  -- Tables and sequences created later by migrations (as kito_owner) are granted automatically.
  ALTER DEFAULT PRIVILEGES FOR ROLE ${POSTGRES_USER} IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO kito_app, kito_worker;
  ALTER DEFAULT PRIVILEGES FOR ROLE ${POSTGRES_USER} IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO kito_app, kito_worker;
SQL
