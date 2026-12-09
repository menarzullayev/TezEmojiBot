# AGENTS.md

Rules for humans and coding agents working in this repository. The full onboarding guide is in CONTRIBUTING.md.

## Commands
- `make install-dev`: install runtime and dev dependencies (Python 3.14, uv.lock).
- `make test` / `make test-unit`: full suite / unit tests only.
- `make lint` and `make fmt`: ruff check and format. `make check` runs lint and the full suite.
- `make coverage`: the coverage report must stay at or above the threshold in the Makefile.
- Local bot and worker: `make dev` and `make worker`.

## Layout
- `src/tezemoji/`: application code (presentation, modules, shared).
- `alembic/`: database migrations. Run `make migrate-test` after changing a migration.
- `locales/`: JSON locales (the runtime source) and `locales/fluent/<lang>/`: Fluent files. `uz/uz.ftl` is generated from `uz.json` and parity-gated; `ru` and `en` are `*.draft.ftl` files awaiting owner review and are not loaded at runtime.
- `scripts/gen_fluent_locales.py`: regenerates the Fluent files from the JSON locales.

## Workflow
- Work on a branch and open a pull request. Do not push to `main` directly; merge only with green CI and the owner's approval.
- Run `make check` before pushing. Database changes also need `make migrate-test`.
- Commit messages follow Conventional Commits. Commits and pull requests carry no AI attribution.
- A behaviour fix starts with a failing test, then the fix.

## Secrets and configuration
- Never commit `.env` or real tokens or DSNs. Commit only `.env.example` and sops-encrypted files; the rules are in `.sops.yaml`.
- Do not deploy from an agent session. Deploys follow `docs/RELEASE_WORKFLOW.md`; rollbacks follow `docs/ROLLBACK.md`.

## Text and i18n
- The Fluent `uz` file must stay in parity with `uz.json` (`tests/unit/test_fluent_parity.py`).
- Changing the ru or en drafts does not change what users see; only the owner's review and a separate change connect them to the running bot.
