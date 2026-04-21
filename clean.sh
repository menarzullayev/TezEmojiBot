#!/usr/bin/env bash
# Loyihadagi barcha keraksiz fayllarni tozalaydi.
# Xavfsiz: Python va Celery keyingi ishga tushirishda o'zi qaytadan yaratadi.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

echo "🧹 TezEmojiBot — loyihani tozalash..."
echo

# ─── Python cache ────────────────────────────────────────────────────────────
echo "→ __pycache__ va .pyc fayllar..."
find . -type d -name "__pycache__" \
    -not -path "./venv/*" \
    -not -path "./.git/*" \
    -exec rm -rf {} + 2>/dev/null || true

find . -type f -name "*.pyc" -o -name "*.pyo" \
    -not -path "./venv/*" \
    -not -path "./.git/*" \
    -delete 2>/dev/null || true

# ─── Test artifaktlar ────────────────────────────────────────────────────────
echo "→ Test artifaktlar (.coverage, htmlcov, .pytest_cache)..."
rm -rf .coverage htmlcov .pytest_cache

# ─── Celery Beat schedule DB ─────────────────────────────────────────────────
echo "→ celerybeat-schedule.db..."
rm -f celerybeat-schedule.db

# ─── Scratch fayllar ─────────────────────────────────────────────────────────
echo "→ Scratch fayllar (tree.txt va shunga o'xshashlar)..."
rm -f tree.txt

# ─── Temp/download papkalar (bo'sh bo'lsa) ───────────────────────────────────
echo "→ Bo'sh temp papkalar..."
for dir in downloads temp logs; do
    if [ -d "$dir" ] && [ -z "$(ls -A "$dir" 2>/dev/null)" ]; then
        rmdir "$dir"
        echo "   '$dir' bo'sh edi, o'chirildi."
    fi
done

echo
echo "✅ Tozalash tugadi."

# ─── Qancha joy bo'shatildi ──────────────────────────────────────────────────
echo
echo "Loyiha hajmi (venv va .git dan tashqari):"
du -sh --exclude=venv --exclude=.git . 2>/dev/null || du -sh .
