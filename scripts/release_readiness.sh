#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN=python3
RUFF_BIN=ruff
PYTEST_BIN=pytest

if [[ -x ./venv/bin/python ]]; then
  PYTHON_BIN=./venv/bin/python
fi
if [[ -x ./venv/bin/ruff ]]; then
  RUFF_BIN=./venv/bin/ruff
fi
if [[ -x ./venv/bin/pytest ]]; then
  PYTEST_BIN=./venv/bin/pytest
fi

echo "1. Compile smoke..."
"$PYTHON_BIN" -m compileall src/tezemoji main.py main_bot.py main_internal.py main_worker.py alembic/env.py

echo "2. Ruff..."
"$RUFF_BIN" check src/tezemoji scripts alembic main.py main_bot.py main_internal.py main_worker.py sitecustomize.py tests

echo "3. Import smoke / preflight..."
./scripts/preflight.sh

echo "4. Migration smoke..."
./scripts/test_migrations.sh

echo "5. Test suite..."
"$PYTEST_BIN" tests/unit tests/integration tests/e2e -q

echo "release-readiness-ok"
