#!/bin/bash

# --- Color Definitions ---
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

echo -e "${GREEN}>>> TezEmojiBot Premium (Python 3.12) o'rnatish boshlandi...${NC}"

# 1. Tizimni yangilash va kerakli paketlarni o'rnatish
echo -e "${CYAN}>>> 1. Redis, FFmpeg va Python 3.12 o'rnatilmoqda...${NC}"
sudo apt-get update
sudo apt-get install -y python3.12 python3.12-venv python3.12-dev ffmpeg redis-server libglib2.0-0

# 2. Redis xizmatini yoqish
echo -e "${CYAN}>>> 2. Redis xizmati ishga tushirilmoqda...${NC}"
sudo systemctl enable redis-server
sudo systemctl start redis-server

# 3. Virtual muhit yaratish
echo -e "${CYAN}>>> 3. Python 3.12 Virtualenv yaratilmoqda...${NC}"
if [ -d "venv" ]; then
    echo -e "${YELLOW}Eski 'venv' topildi. Uni yangilash tavsiya etiladi.${NC}"
else
    python3.12 -m venv venv
fi

# 4. Virtual muhitni faollashtirish va kutubxonalarni o'rnatish
echo -e "${CYAN}>>> 4. Kutubxonalar o'rnatilmoqda...${NC}"
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 5. Kerakli papkalarni yaratish
echo -e "${CYAN}>>> 5. Ishchi papkalar yaratilmoqda...${NC}"
mkdir -p downloads temp db logs

echo -e "${GREEN}>>> O'rnatish yakunlandi! ✅${NC}"
echo -e "${CYAN}>>> 6. Migratsiyalar qo'llanmoqda...${NC}"
./scripts/migrate.sh
echo -e "${YELLOW}------------------------------------------------------------${NC}"
echo -e "${GREEN}Botingizni ishga tushirish uchun quyidagi 2 ta jarayonni yoqing:${NC}"
echo -e "${CYAN}1. Asosiy Bot: ${NC} ./venv/bin/python main_bot.py"
echo -e "${CYAN}2. Celery Worker: ${NC} ./venv/bin/python main_worker.py"
echo -e "${CYAN}3. Preflight: ${NC} ./scripts/preflight.sh"
echo -e "${YELLOW}------------------------------------------------------------${NC}"
echo -e "${GREEN}Maslahat: Har doim fonda ishlashi uchun 'systemd' yoki 'screen' dan foydalaning.${NC}"
