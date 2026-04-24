#!/usr/bin/env bash
# Restart TezEmojiBot systemd services.
#
# Usage:
#   ./deploy/restart.sh           — migrate + restart all three services
#   ./deploy/restart.sh bot       — restart bot only (no migration)
#   ./deploy/restart.sh worker    — restart worker only
#   ./deploy/restart.sh beat      — restart beat only

set -euo pipefail

DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$DEPLOY_DIR")"

SUDO=""
[[ ${EUID:-$(id -u)} -ne 0 ]] && SUDO="sudo"

SERVICE="${1:-all}"

_restart_svc() {
    local svc="$1"
    if $SUDO systemctl is-enabled --quiet "$svc" 2>/dev/null; then
        echo "  Restarting ${svc}..."
        $SUDO systemctl restart "$svc"
        status=$($SUDO systemctl is-active "$svc" 2>/dev/null || echo "unknown")
        echo "  ✓ ${svc}: ${status}"
    else
        echo "  – ${svc} not found / not enabled, skipping"
    fi
}

case "$SERVICE" in
    bot)
        _restart_svc tezemojibot
        ;;
    worker)
        _restart_svc tezemojibot_worker
        ;;
    beat)
        _restart_svc tezemojibot_beat
        ;;
    all)
        echo "Running migrations..."
        "$ROOT_DIR/scripts/migrate.sh"

        $SUDO systemctl daemon-reload

        _restart_svc tezemojibot
        _restart_svc tezemojibot_worker
        _restart_svc tezemojibot_beat

        echo ""
        echo "All services restarted."
        ;;
    *)
        echo "Usage: $0 [bot|worker|beat|all]" >&2
        exit 1
        ;;
esac
