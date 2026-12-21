.DEFAULT_GOAL := help
UV ?= uv
PY_PATH := packages/common:verticals/healthcare/mock_backend:integrations/medivault:integrations/telephony:services/orchestrator:services/gateway
DB_URL ?= postgresql://miva:miva@localhost:5432/miva

.PHONY: help install lint format typecheck test hygiene check up down logs mock-backend gateway scenarios

help: ## Show available targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "} {printf "  %-12s %s\n", $$1, $$2}'

install: ## Install the dev toolchain into .venv (uses uv.lock)
	$(UV) sync --frozen

lint: ## Lint and check formatting
	$(UV) run --frozen ruff check .
	$(UV) run --frozen ruff format --check .

format: ## Auto-format and apply safe lint fixes
	$(UV) run --frozen ruff format .
	$(UV) run --frozen ruff check --fix .

typecheck: ## Run mypy in strict mode
	$(UV) run --frozen mypy

test: ## Run the test suite
	$(UV) run --frozen pytest

hygiene: ## Block weights, audio, env files, keys and oversized files
	$(UV) run --frozen python scripts/check_repo_hygiene.py

check: lint typecheck test hygiene ## Everything CI runs

up: ## Start local dependencies (PostgreSQL, Valkey/Redis-compatible)
	docker compose up -d

down: ## Stop local dependencies
	docker compose down

logs: ## Follow local dependency logs
	docker compose logs -f

mock-backend: ## Run the mock appointment API on :8100 (synthetic data, not MediVault)
	PYTHONPATH=$(PY_PATH) MIVA_DATABASE_URL=$(DB_URL) $(UV) run --frozen uvicorn miva_mock_backend.app:create_app --factory --port 8100

gateway: ## Run the gateway (test calls, browser client, telephony streams) on :8000
	PYTHONPATH=$(PY_PATH) $(UV) run --frozen uvicorn miva_gateway.app:create_app --factory --port 8000

scenarios: ## Run the healthcare scenario suites (wipes the database in EVAL_DB_URL)
	PYTHONPATH=$(PY_PATH) $(UV) run --frozen python scripts/run_scenarios.py $${EVAL_DB_URL:?set EVAL_DB_URL}
