# Release Notes

## TezEmojiBot 2.0.0

This release moves the project from a fast-growing bot codebase into a much more structured, enterprise-oriented architecture.

### Highlights
- New layered architecture under `src/tezemoji`
- Clear runtime split for bot, worker, and internal API
- Repository and service layers for DB-heavy flows
- Alembic-first migration workflow
- Readiness and operational hardening
- Organized unit, integration, and e2e test structure
- CI workflow for ongoing quality checks

### Operational impact
- Schema management now depends on Alembic migrations instead of runtime bootstrap SQL.
- Restart flow is standardized through `restart.sh`, which runs migrations before restarting services.
- Internal health now includes a readiness endpoint for safer rollout checks.

### Verification completed
- Migration rollback/upgrade test completed successfully
- Full automated test suite passed
- Services restarted successfully and both bot and worker remained `active`

### Recommended rollout usage
```bash
./scripts/preflight.sh
./restart.sh
```

### Notes
- This release preserves compatibility wrappers for older import paths to reduce breakage during transition.
- The next recommended work is to thin handlers further and gradually reduce compatibility facade surface area.

