.PHONY: dev down logs migrate revision test lint fmt shell-api frontend

COMPOSE_DEV = docker compose -f docker-compose.platform.yml -f docker-compose.dev.yml

dev:            ## Start the local stack (fake engine, mailpit)
	$(COMPOSE_DEV) up -d --build db redis api worker beat mailpit

down:
	$(COMPOSE_DEV) down

logs:
	$(COMPOSE_DEV) logs -f api worker beat

migrate:        ## Apply Alembic migrations with the owner role
	$(COMPOSE_DEV) run --rm api alembic upgrade head

revision:       ## make revision m="add domains"
	$(COMPOSE_DEV) run --rm api alembic revision --autogenerate -m "$(m)"

test:           ## Backend unit tests
	$(COMPOSE_DEV) run --rm --no-deps api pytest -q tests/unit

lint:
	$(COMPOSE_DEV) run --rm --no-deps api sh -c "ruff check app tests && mypy app"

fmt:
	$(COMPOSE_DEV) run --rm --no-deps api ruff format app tests

shell-api:
	$(COMPOSE_DEV) exec api bash

frontend:       ## Run the Vite dev server on the host
	cd frontend && npm install && npm run dev
