#!/usr/bin/env bash
# Install git hooks for this project.
# Run once after cloning: ./scripts/install_hooks.sh

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOOKS_DIR="$ROOT_DIR/.git/hooks"

if [[ ! -d "$HOOKS_DIR" ]]; then
    echo "ERROR: $HOOKS_DIR not found. Is this a git repository?" >&2
    exit 1
fi

# ─── pre-push ────────────────────────────────────────────────────────────────
cat > "$HOOKS_DIR/pre-push" <<'HOOK'
#!/usr/bin/env bash
# pre-push: run the full test suite before every git push.
# Exit 1 to abort the push if tests fail.

set -euo pipefail

ROOT_DIR="$(git rev-parse --show-toplevel)"
cd "$ROOT_DIR"

PYTEST_BIN=pytest
if [[ -x ./venv/bin/pytest ]]; then
    PYTEST_BIN=./venv/bin/pytest
fi

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  pre-push: running test suite…"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

if PYTHONPATH=src:. "$PYTEST_BIN" --tb=short -q; then
    echo "✓ All tests passed — push allowed."
    exit 0
else
    echo ""
    echo "✗ Tests FAILED — push blocked."
    echo "  Fix the failing tests or use --no-verify to skip (not recommended)."
    exit 1
fi
HOOK

chmod +x "$HOOKS_DIR/pre-push"

echo "✓ pre-push hook installed: $HOOKS_DIR/pre-push"

# ─── pre-commit (ruff + legacy imports) ──────────────────────────────────────
PRECOMMIT_BIN=pre-commit
if [[ -x "$ROOT_DIR/venv/bin/pre-commit" ]]; then
    PRECOMMIT_BIN="$ROOT_DIR/venv/bin/pre-commit"
fi

if command -v "$PRECOMMIT_BIN" &>/dev/null; then
    cd "$ROOT_DIR"
    "$PRECOMMIT_BIN" install
    echo "✓ pre-commit hooks installed (ruff lint + format + legacy import guard)"
else
    echo "⚠  pre-commit not found — skipping pre-commit hook install."
    echo "   Install it with: pip install pre-commit && pre-commit install"
fi

echo ""
echo "The pre-push hook runs the full test suite before each 'git push'."
echo "The pre-commit hook runs ruff lint/format on every commit."
echo "To bypass (emergency only): git push --no-verify / git commit --no-verify"
