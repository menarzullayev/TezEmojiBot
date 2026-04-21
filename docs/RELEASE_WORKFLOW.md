# Release Workflow

## Pre-release checklist
1. Pull latest `main`
2. Run `./scripts/release_readiness.sh`
3. Review `docs/ROLLBACK.md`
4. Confirm `.env` matches production expectations
5. Confirm Postgres and Redis are healthy

## Deploy sequence
1. `git pull origin main`
2. `./scripts/migrate.sh`
3. `sudo ./restart.sh`
4. `curl -fsS http://127.0.0.1:9091/ready`
5. Run manual Telegram smoke flow

## Manual smoke flow
1. `/start`
2. `/stats`
3. `/premium`
4. Send one emoji or sticker and download one format
5. If admin access exists: `/ping` and `/admin`

## Release sign-off
- Services are `active`
- `/ready` returns `200`
- No spike in `task error` metrics
- No rollback triggers from `docs/ROLLBACK.md`
