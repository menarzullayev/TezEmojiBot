#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ -x ./venv/bin/alembic ]]; then
  ALEMBIC=./venv/bin/alembic
else
  ALEMBIC=alembic
fi

PYTHONPATH=src:. "$ALEMBIC" upgrade head

