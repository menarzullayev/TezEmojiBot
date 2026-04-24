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
"$PYTHON_BIN" -m compileall src/tezemoji tezemoji/__init__.py alembic/env.py

echo "2. Ruff..."
"$RUFF_BIN" check src/tezemoji tezemoji/__init__.py scripts alembic tests

echo "3. CLI smoke..."
"$PYTHON_BIN" -m tezemoji.cli --help >/dev/null
"$PYTHON_BIN" -m tezemoji.cli run-worker --help >/dev/null
"$PYTHON_BIN" -m tezemoji.cli run-beat --help >/dev/null

echo "4. Import smoke / preflight..."
./scripts/preflight.sh

echo "5. Migration smoke..."
./scripts/test_migrations.sh

echo "6. Test suite..."
"$PYTEST_BIN" tests/unit tests/integration tests/e2e -q

echo "release-readiness-ok"
