#!/usr/bin/env bash

set -euo pipefail

DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$DEPLOY_DIR")"
cd "$ROOT_DIR"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

echo -e "${GREEN}>>> TezEmojiBot Premium (Python 3.14) o'rnatish boshlandi...${NC}"

echo -e "${CYAN}>>> 1. Redis, FFmpeg va uv o'rnatilmoqda...${NC}"
sudo apt-get update
sudo apt-get install -y curl ffmpeg redis-server libglib2.0-0
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/0.13.13/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"

echo -e "${CYAN}>>> 2. Redis xizmati ishga tushirilmoqda...${NC}"
sudo systemctl enable redis-server
sudo systemctl start redis-server

echo -e "${CYAN}>>> 3-4. venv (Python 3.14) va kutubxonalar (uv.lock) o'rnatilmoqda...${NC}"
UV_PROJECT_ENVIRONMENT=venv uv sync --frozen --extra dev
source venv/bin/activate

echo -e "${CYAN}>>> 5. Ishchi papkalar yaratilmoqda...${NC}"
mkdir -p downloads temp db logs

echo -e "${CYAN}>>> 6. Migratsiyalar qo'llanmoqda...${NC}"
"$ROOT_DIR/scripts/migrate.sh"

echo -e "${CYAN}>>> 7. Systemd servislar o'rnatilmoqda...${NC}"
"$ROOT_DIR/scripts/install_services.sh"

echo -e "${GREEN}>>> O'rnatish yakunlandi! ✅${NC}"
echo -e "${YELLOW}------------------------------------------------------------${NC}"
echo -e "${GREEN}Botni ishga tushirish:${NC}"
echo -e "${CYAN}  ./deploy/restart.sh${NC}"
echo -e "${YELLOW}------------------------------------------------------------${NC}"
