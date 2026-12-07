# Operations Guide

## Runtime
- Preferred CLI: `python -m tezemoji.cli <command>`
- Bot entrypoint: `python -m tezemoji.cli run-bot`
- Worker entrypoint: `python -m tezemoji.cli run-worker`
- Beat entrypoint: `python -m tezemoji.cli run-beat`
- Internal API: `python -m tezemoji.cli run-api`
- Full readiness gate: `./scripts/release_readiness.sh`

## Endpoints
- `/health` returns degraded vs ok status for DB and Redis.
- `/ready` returns readiness status and service version.
- `/metrics` exports Prometheus metrics.

## Standard rollout
1. `./scripts/migrate.sh`
2. `./venv/bin/pytest tests/unit tests/integration tests/e2e -q`
3. `sudo ./restart.sh`
4. Verify `/ready` and `/metrics`.

## Release workflow
1. Run `./scripts/release_readiness.sh`
2. Follow [RELEASE_WORKFLOW.md](./RELEASE_WORKFLOW.md)
3. If alerts trigger after rollout, follow [ROLLBACK.md](./ROLLBACK.md)

## CI runner
- Repo public, CI GitHub-hosted `ubuntu-latest` runner'larida bepul ishlaydi (self-hosted runner olib tashlangan, 2026-12-07).
- ffmpeg va cairo har job boshida `apt-get` bilan o'rnatiladi.

## Observability
- Dashboard asset: `monitoring/grafana/tezemojibot-dashboard.json`
- Grafana provisioning: `monitoring/grafana/provisioning/`
- Prometheus scrape config: `monitoring/prometheus/prometheus.yml`
- Alert rules: `monitoring/prometheus/alerts.yml`
- Reference guide: [OBSERVABILITY_RUNBOOK.md](./OBSERVABILITY_RUNBOOK.md)

## Error budget
- Target availability: `99.5%` monthly for bot and worker combined.
- Immediate rollback trigger: repeated startup failure, DB migration failure, or message processing error spike over `5%` for 10 minutes.
