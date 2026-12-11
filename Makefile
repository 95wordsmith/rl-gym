# Agentic RL Environment Platform — developer commands.
#
# Every target is a thin wrapper around `uv run python scripts/dev.py <command>`, so machines without
# `make` (e.g. Windows) can run exactly the same thing:  uv run python scripts/dev.py test

DEV = uv run python scripts/dev.py

.PHONY: help env setup seed migrate dev api worker test test-fast test-sandbox test-web lint schemas reset-gyms up down logs clean

help:            ## list the available commands
	@$(DEV) help

env:             ## create .env with freshly generated secrets (needs only Python)
	python scripts/dev.py env

setup:           ## install Python + web dependencies, create .env with fresh secrets, build the sandbox image
	$(DEV) setup

migrate:         ## apply database migrations
	$(DEV) migrate

seed:            ## register built-in gyms and tasks, validate every oracle task, create the first admin
	$(DEV) seed

dev:             ## start Postgres + Redis (Docker) and run the API, a worker and the web UI with reload
	$(DEV) dev

api:             ## run only the API (expects Postgres + Redis)
	$(DEV) api

worker:          ## run only a worker (expects Postgres + Redis)
	$(DEV) worker

test:            ## run the whole Python test-suite (unit, gyms, integration, security)
	$(DEV) test

test-fast:       ## unit tests only
	$(DEV) test-fast

test-sandbox:    ## sandbox containment tests (need Docker and the sandbox image)
	$(DEV) test-sandbox

test-web:        ## frontend type-check, lint, unit tests
	$(DEV) test-web

lint:            ## ruff over the Python code
	$(DEV) lint

schemas:         ## re-export the JSON Schemas of all contracts to schemas/
	$(DEV) schemas

reset-gyms:      ## rebuild every gym's template database from its seed
	$(DEV) reset-gyms

up:              ## the whole stack in Docker:  docker compose up --build
	docker compose up --build -d

down:            ## stop the Docker stack (data volumes are kept)
	docker compose down

logs:            ## follow the Docker stack's logs
	docker compose logs -f --tail=100

clean:           ## remove caches (not data)
	$(DEV) clean
