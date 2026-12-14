.DEFAULT_GOAL := help
UV ?= uv

.PHONY: help install lint format typecheck test hygiene check up down logs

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
