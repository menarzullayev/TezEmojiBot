# Changelog

All notable changes to this project will be documented in this file.

## [2.0.0] - 2026-04-21

### Added
- Introduced `src/tezemoji` package with layered architecture: `config`, `infrastructure`, `modules`, `presentation`, and `runtime`.
- Added `Makefile` for standardized task automation (install, test, deploy, logs, etc.).
- Added `locales/` directory with JSON-based internationalization (i18n) support for multiple languages.
- Added explicit entrypoints: `main_bot.py`, `main_worker.py`, and `main_internal.py`.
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
