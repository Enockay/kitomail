# ADR 0001: Modular monolith, transactional outbox, provider adapters

Date: 2026-12-08
Status: Accepted

## Decision

- One FastAPI application split into modules with strict boundaries (blueprint sections 5 to 7).
- The API process never calls the mail engine, DNS providers, relay or payment gateways.
  It writes state plus an outbox event in one transaction; Celery workers do the external call.
- Mail engine, DNS provider and relay sit behind interfaces (`MailEngine`, `DnsProvider`,
  `RelayProvider`). `FakeEngine` lets everything run locally and in CI without a mail server.
- Tenant isolation: repositories filter by `account_id`, and Postgres row level security is a
  second guard. The API connects as `kito_app` (RLS enforced), workers as `kito_worker` (bypass).

## Open

- Mail engine choice (Stalwart or Mailcow) is decided by the phase 0 spike.
- Spaceship record JSON mapping is filled in from recorded real responses.
