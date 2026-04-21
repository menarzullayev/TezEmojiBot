#!/usr/bin/env bash
# Install all 3 systemd service units and enable them.
# Run once as root or with sudo: sudo ./scripts/install_services.sh

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$ROOT_DIR/venv"
USER_NAME="$(stat -c '%U' "$ROOT_DIR")"

install_unit() {
    local name="$1"
    local content="$2"
    echo "$content" > "/etc/systemd/system/${name}.service"
    echo "  ✓ /etc/systemd/system/${name}.service yazildi"
}

install_unit "tezemojibot" "[Unit]
Description=TezEmojiBot - Telegram Premium Emoji Downloader
After=network.target redis.service
Wants=network-online.target redis.service

[Service]
Type=simple
User=$USER_NAME
Group=$USER_NAME
WorkingDirectory=$ROOT_DIR
ExecStart=$VENV/bin/python main_bot.py
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=tezemojibot
LimitNOFILE=65536

[Install]
WantedBy=multi-user.target"

install_unit "tezemojibot_worker" "[Unit]
Description=TezEmojiBot Celery Worker - Video Rendering
After=network.target redis.service tezemojibot.service
Wants=network-online.target redis.service

[Service]
Type=simple
User=$USER_NAME
Group=$USER_NAME
WorkingDirectory=$ROOT_DIR
Environment=PYTHONPATH=src:.
ExecStart=$VENV/bin/celery -A tezemoji.infrastructure.queue.celery_app worker --loglevel=info
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal
SyslogIdentifier=tezemojibot-worker

[Install]
WantedBy=multi-user.target"

install_unit "tezemojibot_beat" "[Unit]
Description=TezEmojiBot Celery Beat - Scheduled Broadcasts
After=network.target redis.service tezemojibot_worker.service
Wants=network-online.target redis.service

[Service]
Type=simple
User=$USER_NAME
Group=$USER_NAME
WorkingDirectory=$ROOT_DIR
Environment=PYTHONPATH=src:.
ExecStart=$VENV/bin/celery -A tezemoji.infrastructure.queue.celery_app beat --loglevel=info
Restart=always
RestartSec=15
StandardOutput=journal
StandardError=journal
SyslogIdentifier=tezemojibot-beat

[Install]
WantedBy=multi-user.target"

systemctl daemon-reload

for svc in tezemojibot tezemojibot_worker tezemojibot_beat; do
    systemctl enable "$svc"
    echo "  ✓ $svc enabled"
done

echo ""
echo "Barcha servislar o'rnatildi. Ishga tushirish uchun:"
echo "  sudo ./restart.sh"
