#!/usr/bin/env bash

set -euo pipefail

DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$DEPLOY_DIR")"

if [[ ${EUID:-$(id -u)} -eq 0 ]]; then
  SUDO=""
else
  SUDO="sudo"
fi

services=(
  tezemojibot
  tezemojibot_worker
  tezemojibot_beat
)

echo "Running migrations..."
"$ROOT_DIR/scripts/migrate.sh"

echo "Reloading systemd daemon..."
$SUDO systemctl daemon-reload

for service in "${services[@]}"; do
  echo "Restarting ${service}..."
  $SUDO systemctl restart "${service}"
done

echo
echo "Service status:"
for service in "${services[@]}"; do
  status=$($SUDO systemctl is-active "$service" 2>/dev/null || true)
  echo "  $service: $status"
done
