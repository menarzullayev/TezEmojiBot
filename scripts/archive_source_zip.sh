#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

MODE="worktree"
PREFIX="TezEmojiBot"
INCLUDE_TESTS=1
MINIMAL=0
OUTPUT=""

usage() {
    cat <<'EOF'
Usage:
  scripts/archive_source_zip.sh [options]

Options:
  -o, --output PATH   Write zip to PATH.
  --prefix NAME       Top-level folder name inside the archive. Default: TezEmojiBot
  --head              Archive the last committed HEAD snapshot.
  --worktree          Archive the current tracked working tree. Default.
  --no-tests          Exclude tests/ from the archive.
  --minimal           Exclude docs/ and planning markdown files in addition to tests.
  -h, --help          Show this help text.

Examples:
  scripts/archive_source_zip.sh
  scripts/archive_source_zip.sh --head --output /tmp/tezemojibot-source.zip
  scripts/archive_source_zip.sh --minimal --no-tests
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        -o|--output)
            OUTPUT="$2"
            shift 2
            ;;
        --prefix)
            PREFIX="$2"
            shift 2
            ;;
        --head)
            MODE="head"
            shift
            ;;
        --worktree)
            MODE="worktree"
            shift
            ;;
        --no-tests)
            INCLUDE_TESTS=0
            shift
            ;;
        --minimal)
            MINIMAL=1
            INCLUDE_TESTS=0
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown argument: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
done

require_cmd() {
    if ! command -v "$1" >/dev/null 2>&1; then
        echo "Required command not found: $1" >&2
        exit 1
    fi
}

require_cmd git

cd "$PROJECT_ROOT"

if ! git rev-parse --show-toplevel >/dev/null 2>&1; then
    echo "This script must be run inside a git repository." >&2
    exit 1
fi

timestamp="$(date -u +%Y%m%d-%H%M%S)"
if [[ -z "$OUTPUT" ]]; then
    OUTPUT="${PROJECT_ROOT}/${PREFIX}-source-${timestamp}.zip"
fi

mkdir -p "$(dirname "$OUTPUT")"
OUTPUT="$(cd "$(dirname "$OUTPUT")" && pwd)/$(basename "$OUTPUT")"

tmpdir="$(mktemp -d)"
cleanup() {
    rm -rf "$tmpdir"
}
trap cleanup EXIT

archive_root="${tmpdir}/${PREFIX}"
mkdir -p "$archive_root"

copy_tracked_worktree() {
    while IFS= read -r -d '' path; do
        [[ -e "$path" ]] || continue
        cp -a --parents "$path" "$archive_root"
    done < <(git ls-files -z)
}

copy_head_snapshot() {
    git archive --format=tar HEAD | tar -xf - -C "$archive_root"
}

prune_path() {
    local rel="$1"
    rm -rf "${archive_root:?}/${rel}"
}

if [[ "$MODE" == "head" ]]; then
    copy_head_snapshot
else
    copy_tracked_worktree
fi

# Defensive cleanup for generated files that should never be in a clean source bundle.
for rel in \
    ".git" \
    "venv" \
    ".venv" \
    "env" \
    ".mypy_cache" \
    ".pytest_cache" \
    ".ruff_cache" \
    ".cache" \
    ".vscode" \
    "__pycache__" \
    "htmlcov" \
    ".coverage" \
    "coverage.xml" \
    "celerybeat-schedule.db" \
    "downloads" \
    "temp" \
    "logs" \
    "scratch" \
    "struct.txt"; do
    prune_path "$rel"
done

find "$archive_root" \
    \( -name '__pycache__' -o -name '*.pyc' -o -name '*.pyo' -o -name '*.log' -o -name '*.db' -o -name '*.sqlite' -o -name '*.sqlite3' \) \
    -exec rm -rf {} +

if [[ "$INCLUDE_TESTS" -eq 0 ]]; then
    prune_path "tests"
fi

if [[ "$MINIMAL" -eq 1 ]]; then
    prune_path "docs"
    prune_path "plans"
    prune_path ".github"
    for rel in README.md CHANGELOG.md CONTRIBUTING.md plans/master-plan.md plans/roadmap.md docs/MONITORING_RUNBOOK.md docs/RESILIENCE.md; do
        prune_path "$rel"
    done
fi

rm -f "$OUTPUT"
if command -v zip >/dev/null 2>&1; then
    (
        cd "$tmpdir"
        zip -qr "$OUTPUT" "$PREFIX"
    )
elif command -v python3 >/dev/null 2>&1; then
    ARCHIVE_SOURCE_ROOT="$archive_root" ARCHIVE_PREFIX="$PREFIX" ARCHIVE_OUTPUT="$OUTPUT" python3 - <<'PY'
import os
import zipfile

source_root = os.environ["ARCHIVE_SOURCE_ROOT"]
prefix = os.environ["ARCHIVE_PREFIX"]
output = os.environ["ARCHIVE_OUTPUT"]

with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for root, dirs, files in os.walk(source_root):
        dirs.sort()
        files.sort()
        rel_root = os.path.relpath(root, source_root)
        if rel_root == ".":
            rel_root = ""
        if not files and not dirs:
            arcname = os.path.join(prefix, rel_root) + "/"
            zf.writestr(arcname, "")
        for name in files:
            full_path = os.path.join(root, name)
            rel_path = os.path.join(prefix, rel_root, name) if rel_root else os.path.join(prefix, name)
            zf.write(full_path, rel_path)
PY
else
    echo "Neither zip nor python3 is available to build a .zip archive." >&2
    exit 1
fi

echo "Created clean source archive:"
echo "  $OUTPUT"
echo
echo "Mode: $MODE"
if [[ "$MINIMAL" -eq 1 ]]; then
    echo "Profile: minimal"
elif [[ "$INCLUDE_TESTS" -eq 0 ]]; then
    echo "Profile: source-without-tests"
else
    echo "Profile: full-source"
fi
