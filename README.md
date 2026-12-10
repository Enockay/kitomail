# KitoMail

Multi-tenant mail hosting platform for Blackie Networks. A customer adds a domain, the platform
configures DNS through the provider's API (Spaceship first), and mailboxes get a device setup page.
The full design is in the platform blueprint (kept outside git).

## Layout

```
backend/          FastAPI modular monolith, Celery workers, Alembic migrations
frontend/         React + TypeScript + Vite dashboard
infra/mailstack/  Postfix, Dovecot, rspamd, OpenDKIM (the mail engine, deployed with Coolify)
infra/            Caddy, Postgres init, backups, monitoring
docs/             ADRs, runbooks, TLS notes
```

Backend modules live in `backend/app/modules/<name>/` and follow one shape:
`models.py`, `schemas.py`, `repo.py`, `service.py`, `router.py`, `events.py`.
A module never imports another module's `models` or `repo`. It calls that module's `service`
or reacts to its outbox event.

## Compose files

| File | What it runs | Where |
|---|---|---|
| `docker-compose.yml` | Mail stack: Postfix, Dovecot, rspamd (spam filtering and DKIM signing) | Coolify (uses the shared Coolify Postgres) |
| `docker-compose.coolify.yml` | Platform: migrations, API, workers, scheduler, Redis, web (nginx + React app) | Coolify (uses the shared Coolify Postgres, Traefik for TLS) |
| `docker-compose.platform.yml` + `docker-compose.dev.yml` | Platform with its own Postgres, Redis and Mailpit | Local development |

The platform talks to the mail engine only through the `MailEngine` adapter
(`backend/app/modules/engine/`). Locally it uses a fake engine, so the mail stack is not needed.

## Local development

```bash
cp .env.example .env        # then fill in secrets (see comments in the file)
make dev                    # db, redis, api (hot reload), worker, beat, mailpit
make migrate                # apply migrations
make test                   # backend unit tests
make frontend               # Vite dev server on http://localhost:5173
```

- API docs: http://localhost:8000/api/docs
- Mailpit (catches platform email): http://localhost:8025
- Local development uses `ENGINE_KIND=fake`, so no mail server is needed.

## Roadmap

| Phase | Scope | Status |
|---|---|---|
| 0 | Engine spike (Stalwart vs Mailcow), Spaceship API script | Not started |
| 1 | Backend core: auth, accounts, domains, DNS plan/apply, mailboxes, outbox | Foundations in place |
| 2 | Dashboard, add domain wizard, device setup, autoconfig | Shell in place |
| 3 | Plans, trial, Paystack / M-Pesa, relay | |
| 4 | Hardening: abuse, monitoring, backups, security review | |
