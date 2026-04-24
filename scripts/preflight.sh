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
from tezemoji import cli
from tezemoji.config import settings as config
from tezemoji.infrastructure.db.database import init_db
from tezemoji.presentation.bot.handlers import admin, premium, user
from tezemoji.runtime import bot_app, internal_api
from tezemoji.runtime import tasks
print(
    "smoke-ok",
    bool(config.BOT_USERNAME),
    callable(init_db),
    callable(cli.run_bot),
    callable(cli.run_worker),
    callable(cli.run_api),
    callable(bot_app.run),
    callable(internal_api.serve_internal_api),
    hasattr(tasks, "process_sticker_task"),
    bool(admin.router),
    bool(premium.router),
    bool(user.router),
)
PY

echo "Checking bot internal API path assumptions..."
curl -fsS http://127.0.0.1:9091/health >/dev/null || true
