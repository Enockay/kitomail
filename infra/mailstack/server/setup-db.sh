#!/bin/sh
# Set up the mail-stack tables inside the existing KitoMail database (Kitodatabase), in their own
# schema "mail", plus a read-only login for Postfix and Dovecot. The platform keeps the public
# schema, where it has tables with the same names (domains, mailboxes, aliases).
# The read-only role's search_path is "mail", so the Postfix and Dovecot queries need no change.
# Safe to run more than once.
#
# Usage (on the server):  sh setup-db.sh <postgres-container> <path-to-env-file>
# The env file holds DB_USER and DB_PASSWORD (the same values as the mail stack's Coolify variables).
set -eu

PG_CONTAINER="$1"
ENV_FILE="$2"
SCHEMA_SQL="$(dirname "$0")/../postgres/schema.sql"

DB_USER=$(grep '^DB_USER=' "$ENV_FILE" | cut -d= -f2-)
DB_PASSWORD=$(grep '^DB_PASSWORD=' "$ENV_FILE" | cut -d= -f2-)

psql_owner() {
    docker exec -i "$PG_CONTAINER" sh -c \
        'psql -v ON_ERROR_STOP=1 -q -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ro="$0" -v ro_pw="$1"' \
        "$DB_USER" "$DB_PASSWORD"
}

# Schema and read-only role.
psql_owner <<'SQL'
CREATE SCHEMA IF NOT EXISTS mail;
SELECT NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'ro') AS need_role \gset
\if :need_role
CREATE ROLE :"ro" LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
\endif
ALTER ROLE :"ro" PASSWORD :'ro_pw';
ALTER ROLE :"ro" SET search_path = mail;
SQL

# Tables, created inside the mail schema.
{ echo "SET search_path TO mail;"; cat "$SCHEMA_SQL"; } | psql_owner

# Read access to the mail schema only.
psql_owner <<'SQL'
GRANT USAGE ON SCHEMA mail TO :"ro";
GRANT SELECT ON mail.domains, mail.mailboxes, mail.aliases TO :"ro";
SQL

echo "Schema mail ready; $DB_USER has read-only access to it."
