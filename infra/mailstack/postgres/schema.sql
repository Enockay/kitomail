-- KitoMail mail-stack schema
-- Phase 1 scope only: the tables Postfix and Dovecot read (and, for used_mb, write back to).
-- Full customer/billing schema (customers, plans, subscriptions, invoices, ...) comes in later phases
-- and will live in the api/ service's own migrations, in the same database.

CREATE TABLE IF NOT EXISTS domains (
    id            SERIAL PRIMARY KEY,
    domain_name   VARCHAR(255) NOT NULL UNIQUE,
    active        BOOLEAN NOT NULL DEFAULT true,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS mailboxes (
    id              SERIAL PRIMARY KEY,
    domain_id       INTEGER NOT NULL REFERENCES domains(id) ON DELETE CASCADE,
    local_part      VARCHAR(255) NOT NULL,
    password_hash   VARCHAR(255) NOT NULL, -- Dovecot SHA512-CRYPT, generated with `doveadm pw`
    quota_mb        INTEGER NOT NULL DEFAULT 1024,
    used_mb         INTEGER NOT NULL DEFAULT 0,
    active          BOOLEAN NOT NULL DEFAULT true,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (domain_id, local_part)
);

CREATE TABLE IF NOT EXISTS aliases (
    id                    SERIAL PRIMARY KEY,
    domain_id             INTEGER NOT NULL REFERENCES domains(id) ON DELETE CASCADE,
    source_address        VARCHAR(255) NOT NULL,
    destination_address   VARCHAR(255) NOT NULL,
    active                BOOLEAN NOT NULL DEFAULT true,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (domain_id, source_address)
);

-- NOTE: the architecture calls for a dedicated low-privilege read-mostly role for
-- Postfix/Dovecot, separate from the app's own DB user. That needs CREATEROLE, which
-- the managed Coolify Postgres user doesn't have. Postfix/Dovecot connect with the
-- same app DB user for now (infra/mailstack/.env) — revisit if/when we're on a Postgres
-- instance we administer directly.
