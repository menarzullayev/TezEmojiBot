#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN=python3
if [[ -x ./venv/bin/python ]]; then
  PYTHON_BIN=./venv/bin/python
fi

echo "Running import smoke..."
PYTHONPATH=src:. "$PYTHON_BIN" - <<'PY'
import config
import db.database as db
import handlers.admin
import handlers.premium
import handlers.user
import main_bot
import main_internal
import main_worker
import tasks
print("smoke-ok", bool(config.BOT_USERNAME), hasattr(db, "init_db"), hasattr(tasks, "process_sticker_task"))
PY

echo "Checking bot internal API path assumptions..."
curl -fsS http://127.0.0.1:9091/health >/dev/null || true

