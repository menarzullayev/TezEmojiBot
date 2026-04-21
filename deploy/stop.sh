#!/usr/bin/env bash
# Stop all TezEmojiBot services gracefully.

set -euo pipefail

SUDO=""
[[ ${EUID:-$(id -u)} -ne 0 ]] && SUDO="sudo"

SERVICES=(tezemojibot_beat tezemojibot_worker tezemojibot)

echo "TezEmojiBot to'xtatilmoqda..."
for svc in "${SERVICES[@]}"; do
    if $SUDO systemctl is-active --quiet "$svc" 2>/dev/null; then
        $SUDO systemctl stop "$svc"
        echo "  ✓ $svc to'xtatildi"
    else
        echo "  – $svc allaqachon to'xtagan"
    fi
done

echo ""
echo "Holat:"
for svc in "${SERVICES[@]}"; do
    status=$($SUDO systemctl is-active "$svc" 2>/dev/null || true)
    echo "  $svc: $status"
done
