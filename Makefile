.PHONY: help install install-api install-web dev-api dev-web floor lint-api test-api test-postgres eval-smoke lint-web build-web doctor-web test-web check-links audit check compose-up compose-test-up compose-down

help:
	@echo "install          Install backend and frontend dependencies"
	@echo "dev-api          Run the FastAPI development server"
	@echo "dev-web          Run the Vite development server"
	@echo "check            Run all local quality gates"
	@echo "floor            Guard constraints against being weakened"
	@echo "compose-up       Start PostgreSQL/pgvector for development"
	@echo "compose-test-up  Start the isolated test database"
	@echo "compose-down     Stop local infrastructure"

install: install-api install-web

install-api:
	cd apps/api && uv sync --extra dev

install-web:
	npm ci --prefix apps/web

dev-api:
	cd apps/api && uv run uvicorn text_to_sql_api.api.main:app --reload --host $${TEXT_TO_SQL_API_HOST:-127.0.0.1} --port $${TEXT_TO_SQL_API_PORT:-8000}

dev-web:
	npm --prefix apps/web run dev

floor:
	node scripts/floor-guard.mjs --base origin/main

lint-api:
	cd apps/api && uv run ruff check .
	cd apps/api && uv run ruff format --check .
	cd apps/api && uv run mypy src tests tests_postgres

test-api:
	bash scripts/run_postgres_contract_tests.sh

test-postgres:
	bash scripts/run_postgres_contract_tests.sh

eval-smoke:
	cd apps/api && uv run pytest -m eval_smoke --no-cov

lint-web:
	npm --prefix apps/web run lint

build-web:
	npm --prefix apps/web run build

doctor-web:
	cd apps/web && npx astryx doctor --built src

test-web:
	npm --prefix apps/web run test:e2e

check-links:
	uv run --project apps/api python scripts/check_markdown_links.py

audit:
	cd apps/api && uv run pip-audit
	npm audit --prefix apps/web --audit-level=high

check: floor lint-api test-api eval-smoke lint-web build-web doctor-web test-web check-links audit

compose-up:
	docker compose up -d postgres
	bash scripts/apply_application_migrations.sh

compose-test-up:
	docker compose --profile test up -d postgres-test

compose-down:
	docker compose --profile test down
