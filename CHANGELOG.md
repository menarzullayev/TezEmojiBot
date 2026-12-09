# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Changed
- Job queue moved from Celery to arq (steps a-c): the bot enqueues via arq; `tezemojibot_arq.service` replaces the Celery worker and beat units; `run-beat` is removed; the scheduled-broadcast cron runs inside the arq worker.
- Segmented broadcasts record per-recipient delivery marks; a re-run does not send again to users already reached.
- Worker: Sentry is initialised by `run-worker`; liveness key `arq:tezemoji:health-check` refreshed every 30 s.
- Removed OpenTelemetry/Jaeger tracing and the Vault secret client; secrets move to sops (`.sops.yaml`, `deploy/secrets/`).
- Dependencies: Celery removed; PostgreSQL driver is asyncpg (psycopg2 removed); `fluent.runtime` added for the Fluent locale bundle.
- Removed the transitional `tezemoji.legacy` compatibility layer after migrating all in-repo imports to canonical `src/tezemoji/*` modules.
- Added CI guard `scripts/check_no_legacy_imports.sh` so legacy imports cannot re-enter the codebase.

## [3.0.0] - 2026-04-22

Enterprise-grade architecture upgrade across 7 major pillars.

### Added — #2 Domain-Driven Design (DDD)

- `src/tezemoji/domain/value_objects.py` — Value Objects: `Language`, `SupportedFormat`, `SubscriptionPlan`, `PromoCode`, `RenderQuality`
- `src/tezemoji/domain/entities/user.py` — `User` aggregate root: `assert_not_banned`, `can_download`, `record_download`, `ban/unban`, `collect_events`
- `src/tezemoji/domain/entities/subscription.py` — `Subscription` entity: `is_valid`, `is_expired`, `extend`, `effective_expiry`
- `src/tezemoji/domain/events.py` — 9 immutable domain events: `UserRegistered`, `PremiumActivated`, `PremiumRevoked`, `PromoRedeemed`, `ReferralMilestoneReached`, `StickerConverted`, `DailyLimitExceeded`, `UserBanned`, `UserUnbanned`
- `src/tezemoji/domain/exceptions.py` — Domain exception hierarchy: `DomainError`, `InvalidLanguageError`, `DailyLimitExceededError`, `InvalidPromoCodeError`, `UserBannedError`

### Added — #3 Observability (OpenTelemetry + Jaeger)

- `src/tezemoji/infrastructure/observability/tracing.py` — `init_tracing()` with OTLP/gRPC exporter → Jaeger
- `src/tezemoji/presentation/bot/middleware/tracing_middleware.py` — Per-handler OTel spans with user_id, event_type, duration metrics
- `src/tezemoji/infrastructure/observability/metrics.py` — Added: `handler_duration_seconds`, `db_query_duration_seconds`, `handler_errors_total`, `circuit_breaker_state`, `retries_total`
- `docker-compose.jaeger.yml` — Jaeger all-in-one container (ports 16686 UI, 4317 OTLP gRPC)
- `docs/OBSERVABILITY_RUNBOOK.md`, `docs/JAEGER_SETUP.md` — Setup and usage docs

### Added — #4 Resilience (Circuit Breaker + Retry)

- `src/tezemoji/infrastructure/resilience/circuit_breaker.py` — `CircuitBreaker` (CLOSED/OPEN/HALF_OPEN state machine) + `with_circuit_breaker` decorator with exponential backoff
- `src/tezemoji/infrastructure/resilience/adapters.py` — Pre-configured breakers: `telegram_breaker`, `db_breaker`, `conversion_breaker`
- `docs/RESILIENCE.md` — Architecture and tuning docs
- Tests: `tests/unit/test_resilience.py`

### Added — #5 Event-Driven Architecture (EDA)

- `src/tezemoji/infrastructure/events/bus.py` — `EventBus` (in-process async pub/sub, `asyncio.gather` fan-out, singleton)
- `src/tezemoji/infrastructure/events/handlers.py` — Domain event handlers: ad counter, Prometheus metrics, user registration log, referral milestone premium activation, ban/unban Redis cache
- `src/tezemoji/runtime/tasks.py` — Replaced direct ad logic with `StickerConverted` event publish
- `src/tezemoji/modules/users/application/user_service.py` — `UserRegistered` + `ReferralMilestoneReached` events replace direct DB + Telegram calls
- `src/tezemoji/runtime/bot_app.py` — EventBus handler wiring at startup
- Tests: `tests/unit/test_event_bus.py`

### Added — #6 Secret Management (HashiCorp Vault)

- `src/tezemoji/infrastructure/secrets/vault.py` — `VaultClient`: `read_secret`, `write_secret`, `list_secrets`, fail-safe on errors
- `src/tezemoji/infrastructure/secrets/loader.py` — `SecretLoader`: blocking load at startup + async background refresh every 60s with hot-patch of live `config` module (zero-restart rotation)
- `src/tezemoji/config/settings.py` — Added `VAULT_URL`, `VAULT_TOKEN` fields
- `.env` — `VAULT_URL=http://127.0.0.1:8200`, `VAULT_TOKEN=tezemojibot-dev-root`
- Vault Docker: `hashicorp/vault:1.15.6` running on port 8200 with KV v2 secrets at `secret/tezemojibot`
- Tests: `tests/unit/test_secrets.py` (11 tests)

### Added — #7 API Gateway + Versioning

- `src/tezemoji/infrastructure/api/middleware.py` — 3 middleware: `RequestIDMiddleware` (X-Request-ID), `AuthMiddleware` (X-API-Key), `RateLimitMiddleware` (60 req/min per IP, in-process)
- `src/tezemoji/infrastructure/api/v1/routes.py` — `GET /api/v1/{health,stats,users/<id>,bot}`
- `src/tezemoji/infrastructure/api/v2/routes.py` — `GET /api/v2/{health,stats,users/<id>}` with extended response envelope and structured error codes
- `src/tezemoji/infrastructure/api/gateway.py` — aiohttp app factory + `run_gateway()` on port 8080
- `src/tezemoji/config/settings.py` — Added `API_KEY`, `API_GATEWAY_PORT`
- `.env` — `API_KEY=tezemojibot-api-secret-2026`, `API_GATEWAY_PORT=8080`
- Response envelope: `{"api_version": "v1|v2", "request_id": "...", "data": {...}}`
- Tests: `tests/unit/test_api_gateway.py` (17 tests)

### Added — #9 Idempotency (Duplicate Request Protection)

- `src/tezemoji/infrastructure/idempotency/store.py` — `make_key` (sha256[:16] of user_id+sticker_id+fmt), `check_and_reserve` (atomic SET NX, TTL=24h), `mark_done`, `get_state`
- `src/tezemoji/presentation/bot/handlers/user.py` — Idempotency check at both dispatch points (single format + batch loop) before Celery `.delay()`
- `src/tezemoji/runtime/tasks.py` — `idem_key` param added; `mark_done()` called after successful conversion
- Tests: `tests/unit/test_idempotency.py` (15 tests)

### Added — DI Container

- `src/tezemoji/infrastructure/container.py` — `dependency-injector` based DI container with managed DB pool and Redis lifecycle
- `src/tezemoji/presentation/bot/middleware/container_middleware.py` — Injects container resources into handler `data` dict
- `src/tezemoji/infrastructure/interfaces.py` — Abstract repository interfaces
- Tests: `tests/unit/test_container.py`

### Changed

- `src/tezemoji/runtime/bot_app.py` — Startup sequence: Vault init → tracing → DB → DI container → EventBus wiring → EventBus background refresh → internal server → API gateway → polling
- `src/tezemoji/modules/premium/application/premium_service.py` — Uses `SubscriptionPlan.from_key()` and `PromoCode.from_input()` value objects
- `src/tezemoji/presentation/bot/handlers/premium.py` — Removed local `PLANS` dict; delegates to domain value objects
- `tests/unit/test_reliability_concurrency.py` — Updated Redis mock to handle both proc_lock and idempotency SET calls

### Tests

Total: **441 passing** (was 425 before this release)

New test files: `test_domain.py`, `test_event_bus.py`, `test_resilience.py`, `test_secrets.py`, `test_api_gateway.py`, `test_idempotency.py`, `test_container.py`

---

## [2.0.0] - 2026-04-21

### Added
- Introduced `src/tezemoji` package with layered architecture: `config`, `infrastructure`, `modules`, `presentation`, and `runtime`.
- Added `Makefile` for standardized task automation (install, test, deploy, logs, etc.).
- Added `locales/` directory with JSON-based internationalization (i18n) support for multiple languages.
- Added unified CLI entrypoints for bot, worker, beat, and internal API processes.
- Added Alembic migration support with initial schema migration and migration scripts.
- Added operational scripts in `scripts/` and `deploy/` for better project organization.
- Added CI workflow for lint, type-check, and test execution.
- Added readiness endpoint `/ready` and operations documentation.
- Added test segmentation into `tests/unit`, `tests/integration`, and `tests/e2e`.

### Changed
- Migrated dependency management to `pyproject.toml` (PEP 621) as the single source of truth.
- Migrated configuration management to `pydantic-settings` with a fully documented `.env.example`.
- Decoupled UI strings from Python code into external locale JSON files with a dynamic loader.
- Refactored DB access into repository and service layers while preserving backward-compatible wrappers.
- Cleaned up project root by moving dev utilities to `scripts/` and adopting dynamic systemd service generation.
- Standardized deploy and runtime flow to `migrate -> reload -> restart`.
- Switched startup behavior to Alembic-first schema management.
- Updated Docker healthcheck to use internal readiness endpoint.

### Fixed
- Fixed promo state behavior so slash commands are not consumed as promo codes.
- Fixed cache, premium, and compatibility flows during the enterprise refactor.
- Fixed migration hardening gaps by adding `psycopg2-binary` for Alembic PostgreSQL connectivity.

## [1.3.0] - Previous

### Added
- Batch processing for multiple emojis in one message.

## [1.2.0] - Previous

### Added
- PNG export format and static sticker support.

## [1.1.0] - Previous

### Added
- Production-ready rewrite with Celery, Redis, PostgreSQL, and polling mode.
