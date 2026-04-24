PYTHON  := venv/bin/python3
PIP     := venv/bin/pip
PYTEST  := venv/bin/pytest
CELERY  := venv/bin/celery

.DEFAULT_GOAL := help

# ─── Help ─────────────────────────────────────────────────────────────────────
.PHONY: help
help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ─── Setup ────────────────────────────────────────────────────────────────────
.PHONY: venv install install-dev

venv: ## Create Python 3.12 virtual environment
	python3.12 -m venv venv

install: venv ## Install runtime dependencies
	$(PIP) install --upgrade pip
	$(PIP) install -e .

install-dev: venv ## Install all dependencies including dev/test tools
	$(PIP) install --upgrade pip
	$(PIP) install -e ".[dev]"

# ─── Development ──────────────────────────────────────────────────────────────
.PHONY: dev worker beat

dev: ## Run the bot locally (foreground)
	PYTHONPATH=src:. $(PYTHON) -m tezemoji.cli run-bot

worker: ## Run Celery worker locally (foreground)
	PYTHONPATH=src:. $(CELERY) -A tezemoji.infrastructure.queue.celery_app worker --loglevel=info

beat: ## Run Celery beat scheduler locally (foreground)
	PYTHONPATH=src:. $(CELERY) -A tezemoji.infrastructure.queue.celery_app beat --loglevel=info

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
.PHONY: deploy restart stop logs preflight services

deploy: ## First-time server setup (install deps, migrate, install services)
	@bash deploy/deploy.sh

restart: ## Run migrations then restart all systemd services
	@bash deploy/restart.sh

stop: ## Stop all systemd services gracefully
	@bash deploy/stop.sh

logs: ## Tail logs (usage: make logs [bot|worker|beat])
	@bash deploy/logs.sh $(filter-out $@,$(MAKECMDGOALS))

preflight: ## Run pre-launch checks (DB, Redis, env vars)
	@bash scripts/preflight.sh

services: ## Install / update systemd unit files
	@bash scripts/install_services.sh

# ─── Maintenance ──────────────────────────────────────────────────────────────
.PHONY: clean hooks release-check

clean: ## Remove __pycache__, .pyc, test artifacts, celerybeat DB
	@bash scripts/clean.sh

hooks: ## Install pre-commit / pre-push git hooks
	@bash scripts/install_hooks.sh

release-check: ## Check release readiness (tests, coverage, migrations)
	@bash scripts/release_readiness.sh

# Prevent make from treating extra args as file targets
%:
	@:
