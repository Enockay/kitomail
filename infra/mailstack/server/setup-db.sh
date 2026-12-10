#!/bin/sh
# Create the mail-stack database and a read-only role for Postfix and Dovecot,
# inside the KitoMail Postgres container. Safe to run more than once.
#
# Usage (on the server):  sh setup-db.sh <postgres-container> <path-to-mailstack-.env>
# The .env must already hold DB_NAME, DB_USER and DB_PASSWORD for the read-only role.
set -eu

PG_CONTAINER="$1"
ENV_FILE="$2"
SCHEMA="$(dirname "$0")/../postgres/schema.sql"

DB_NAME=$(grep '^DB_NAME=' "$ENV_FILE" | cut -d= -f2-)
DB_USER=$(grep '^DB_USER=' "$ENV_FILE" | cut -d= -f2-)
DB_PASSWORD=$(grep '^DB_PASSWORD=' "$ENV_FILE" | cut -d= -f2-)

psql_admin() {
    docker exec -i "$PG_CONTAINER" sh -c 'psql -v ON_ERROR_STOP=1 -q -U "$POSTGRES_USER" -d "$0"' "$1"
}

# Database (CREATE DATABASE cannot run inside a DO block, so check first).
exists=$(docker exec "$PG_CONTAINER" sh -c \
    'psql -Atq -U "$POSTGRES_USER" -d postgres -c "select 1 from pg_database where datname = '"'$DB_NAME'"'"')
[ "$exists" = "1" ] || echo "CREATE DATABASE \"$DB_NAME\";" | psql_admin postgres

# Read-only login role.
psql_admin postgres <<SQL
DO \$\$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '$DB_USER') THEN
    CREATE ROLE "$DB_USER" LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
  END IF;
END \$\$;
ALTER ROLE "$DB_USER" PASSWORD '$DB_PASSWORD';
SQL

# Tables, then read access only.
psql_admin "$DB_NAME" < "$SCHEMA"
psql_admin "$DB_NAME" <<SQL
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO "$DB_USER";
GRANT SELECT ON domains, mailboxes, aliases TO "$DB_USER";
SQL

echo "Database $DB_NAME ready; $DB_USER has read-only access."
