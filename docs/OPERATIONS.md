# Operations Guide

## Runtime
- Bot entrypoint: `python main_bot.py`
- Worker entrypoint: `python main_worker.py`
- Internal API: `python main_internal.py`

## Endpoints
- `/health` returns degraded vs ok status for DB and Redis.
- `/ready` returns readiness status and service version.
- `/metrics` exports Prometheus metrics.

## Standard rollout
1. `./scripts/migrate.sh`
2. `./venv/bin/pytest tests/unit tests/integration tests/e2e -q`
3. `sudo ./restart.sh`
4. Verify `/ready` and `/metrics`.

## Error budget
- Target availability: `99.5%` monthly for bot and worker combined.
- Immediate rollback trigger: repeated startup failure, DB migration failure, or message processing error spike over `5%` for 10 minutes.

