#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

cd "$PROJECT_ROOT"

if rg -n "tezemoji\.legacy" \
    src tests scripts main*.py alembic \
    -g '!**/__pycache__/**' \
    -g '!venv/**'; then
    echo
    echo "Legacy imports are not allowed. Import canonical modules from src/tezemoji instead." >&2
    exit 1
fi

echo "No legacy imports found."
