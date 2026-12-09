PYTHON  := venv/bin/python3
UV_SYNC := UV_PROJECT_ENVIRONMENT=venv uv sync --frozen
PYTEST  := venv/bin/pytest

.DEFAULT_GOAL := help

# ─── Help ─────────────────────────────────────────────────────────────────────
.PHONY: help
help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ─── Setup ────────────────────────────────────────────────────────────────────
.PHONY: install install-dev

install: ## Install runtime dependencies (Python 3.14, uv.lock) into venv/
	$(UV_SYNC)

install-dev: ## Install all dependencies including dev/test tools
	$(UV_SYNC) --extra dev

# ─── Development ──────────────────────────────────────────────────────────────
.PHONY: dev worker

dev: ## Run the bot locally (foreground)
	PYTHONPATH=src:. $(PYTHON) -m tezemoji.cli run-bot

worker: ## Run the arq worker locally (foreground; includes the scheduled-broadcast cron)
	PYTHONPATH=src:. $(PYTHON) -m tezemoji.cli run-worker

# ─── Database ─────────────────────────────────────────────────────────────────
.PHONY: migrate migrate-test

migrate: ## Apply Alembic migrations (production DB)
	@bash scripts/migrate.sh

migrate-test: ## Run migration round-trip tests
	@bash scripts/test_migrations.sh

# ─── Tests ────────────────────────────────────────────────────────────────────
.PHONY: test test-unit test-e2e coverage

test: ## Run full test suite
	$(PYTEST) --tb=short -q

test-unit: ## Run unit tests only
	$(PYTEST) tests/unit/ --tb=short -q

test-e2e: ## Run e2e tests only
	$(PYTEST) tests/e2e/ --tb=short -q

coverage: ## Run tests with coverage report (must stay >=60%)
	@bash scripts/coverage.sh

# ─── Code Quality ─────────────────────────────────────────────────────────────
.PHONY: lint fmt check

lint: ## Run ruff linter
	venv/bin/ruff check src/ tests/

fmt: ## Format code with ruff
	venv/bin/ruff format src/ tests/

check: lint test ## Lint + full test suite

# ─── Deploy / Ops ─────────────────────────────────────────────────────────────
.PHONY: deploy restart restart-bot restart-worker stop logs preflight services

deploy: ## First-time server setup (install deps, migrate, install services)
	@bash deploy/deploy.sh

restart: ## Run migrations then restart all systemd services
	@bash deploy/restart.sh

restart-bot: ## Restart bot service only (no migration)
	@bash deploy/restart.sh bot

restart-worker: ## Restart the arq worker service only
	@bash deploy/restart.sh worker

stop: ## Stop all systemd services gracefully
	@bash deploy/stop.sh

logs: ## Tail logs (usage: make logs [bot|worker])
	@bash deploy/logs.sh $(filter-out $@,$(MAKECMDGOALS))

preflight: ## Run pre-launch checks (DB, Redis, env vars)
	@bash scripts/preflight.sh

services: ## Install / update systemd unit files
	@bash scripts/install_services.sh

# ─── Docker ───────────────────────────────────────────────────────────────────
.PHONY: docker-up docker-down docker-logs docker-scale-worker

docker-up: ## Start all services via docker-compose (builds images)
	docker compose up -d --build

docker-down: ## Stop and remove all docker-compose containers
	docker compose down

docker-logs: ## Tail docker-compose logs (usage: make docker-logs [bot|worker])
	docker compose logs -f $(filter-out $@,$(MAKECMDGOALS))

docker-scale-worker: ## Scale arq workers (usage: make docker-scale-worker N=4)
	docker compose up -d --scale worker=$(N)

# ─── Maintenance ──────────────────────────────────────────────────────────────
.PHONY: clean hooks release-check

clean: ## Remove __pycache__, .pyc and test artifacts
	@bash scripts/clean.sh

hooks: ## Install pre-commit / pre-push git hooks
	@bash scripts/install_hooks.sh

release-check: ## Check release readiness (tests, coverage, migrations)
	@bash scripts/release_readiness.sh

# Prevent make from treating extra args as file targets
%:
	@:
