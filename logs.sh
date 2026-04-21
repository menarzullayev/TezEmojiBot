#!/usr/bin/env bash
# View logs from all TezEmojiBot services.
# Usage:
#   ./logs.sh          — last 50 lines from all services (follow)
#   ./logs.sh bot      — only main bot
#   ./logs.sh worker   — only celery worker
#   ./logs.sh beat     — only celery beat
#   ./logs.sh -n 100   — last 100 lines (follow)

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
