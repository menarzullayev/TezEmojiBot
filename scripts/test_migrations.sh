#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

ALEMBIC=./venv/bin/alembic
PYTHON_BIN=./venv/bin/python

if [[ ! -x "$ALEMBIC" ]]; then
  ALEMBIC=alembic
fi
if [[ ! -x "$PYTHON_BIN" ]]; then
  PYTHON_BIN=python3
fi

BASE_DSN="${POSTGRES_DSN:-$("$PYTHON_BIN" - <<'PY'
from tezemoji.config import settings as config
print(config.POSTGRES_DSN)
PY
)}"

TEST_DB_NAME="tezemojibot_migration_test"
TEST_DSN="${BASE_DSN%/*}/${TEST_DB_NAME}"
ADMIN_DSN="${BASE_DSN%/*}/postgres"
DB_PASSWORD="$("$PYTHON_BIN" - <<'PY'
from tezemoji.config import settings as config
from urllib.parse import urlparse
print(urlparse(config.POSTGRES_DSN).password or "")
PY
)"
export PGPASSWORD="$DB_PASSWORD"

psql "$ADMIN_DSN" -c "DROP DATABASE IF EXISTS ${TEST_DB_NAME};"
psql "$ADMIN_DSN" -c "CREATE DATABASE ${TEST_DB_NAME};"

cleanup() {
  psql "$ADMIN_DSN" -c "DROP DATABASE IF EXISTS ${TEST_DB_NAME};" >/dev/null 2>&1 || true
}
trap cleanup EXIT

SQLALCHEMY_URL="$TEST_DSN" PYTHONPATH=src:. "$ALEMBIC" upgrade head
SQLALCHEMY_URL="$TEST_DSN" PYTHONPATH=src:. "$ALEMBIC" downgrade base
SQLALCHEMY_URL="$TEST_DSN" PYTHONPATH=src:. "$ALEMBIC" upgrade head

echo "migration-test-ok"
