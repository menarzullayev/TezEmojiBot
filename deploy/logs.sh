#!/usr/bin/env bash
# View logs from all TezEmojiBot services.
# Usage:
#   ./deploy/logs.sh          — last 50 lines from all services (follow)
#   ./deploy/logs.sh bot      — only main bot
#   ./deploy/logs.sh worker   — only celery worker
#   ./deploy/logs.sh beat     — only celery beat
#   ./deploy/logs.sh -n 100   — last 100 lines (follow)

set -euo pipefail

LINES=50
FOLLOW="-f"
TARGET="${1:-all}"

case "$TARGET" in
    bot)    UNIT="tezemojibot" ;;
    worker) UNIT="tezemojibot_worker" ;;
    beat)   UNIT="tezemojibot_beat" ;;
    -n)     LINES="${2:-50}"; UNIT="" ;;
    all|*)  UNIT="" ;;
esac

if [[ -n "$UNIT" ]]; then
    exec journalctl -u "$UNIT" -n "$LINES" $FOLLOW
else
    exec journalctl -u tezemojibot -u tezemojibot_worker -u tezemojibot_beat \
        -n "$LINES" $FOLLOW
fi
