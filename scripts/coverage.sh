#!/usr/bin/env bash
# Generate test coverage report.
# Usage:
#   ./scripts/coverage.sh          — terminal + HTML report
#   ./scripts/coverage.sh --open   — open HTML in browser after generation
#   ./scripts/coverage.sh --ci     — terminal only (no HTML), exits non-zero if under threshold

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN=python3
if [[ -x ./venv/bin/python ]]; then
    PYTHON_BIN=./venv/bin/python
fi

PYTEST_BIN=pytest
if [[ -x ./venv/bin/pytest ]]; then
    PYTEST_BIN=./venv/bin/pytest
fi

MODE="${1:-}"

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  TezEmojiBot — Test Coverage Report"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

if [[ "$MODE" == "--ci" ]]; then
    # CI mode: terminal-only, fail if under threshold
    PYTHONPATH=src:. "$PYTEST_BIN" \
        --cov=src/tezemoji \
        --cov-report=term-missing \
        --cov-fail-under=60 \
        -q
else
    # Full mode: terminal + HTML
    PYTHONPATH=src:. "$PYTEST_BIN" \
        --cov=src/tezemoji \
        --cov-report=term-missing \
        --cov-report=html:htmlcov \
        -q

    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "  HTML report: htmlcov/index.html"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    if [[ "$MODE" == "--open" ]]; then
        if command -v xdg-open &>/dev/null; then
            xdg-open htmlcov/index.html
        elif command -v open &>/dev/null; then
            open htmlcov/index.html
        else
            echo "Cannot auto-open browser. Open htmlcov/index.html manually."
        fi
    fi
fi
