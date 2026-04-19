#!/bin/bash

# --- Color Definitions ---
GREEN='\033[0;32m'
NC='\033[0m' # No Color

echo -e "${GREEN}>>> Telegram Emoji Botni o'rnatish boshlandi...${NC}"

# 1. Tizimni yangilash
echo -e "${GREEN}>>> Tizim yangilanmoqda...${NC}"
sudo apt-get update && sudo apt-get upgrade -y

# 2. Python va FFmpeg o'rnatish
echo -e "${GREEN}>>> Python va FFmpeg o'rnatilmoqda...${NC}"
sudo apt-get install -y python3 python3-pip python3-venv ffmpeg libglib2.0-0

# 3. Virtual muhit yaratish
echo -e "${GREEN}>>> Virtualenv yaratilmoqda...${NC}"
python3 -m venv venv
source venv/bin/activate

# 4. Kutubxonalarni o'rnatish
echo -e "${GREEN}>>> Kutubxonalar o'rnatilmoqda...${NC}"
pip install --upgrade pip
pip install -r requirements.txt

# 5. Papkalarni tekshirish
echo -e "${GREEN}>>> Papkalar yaratilmoqda...${NC}"
mkdir -p downloads temp db

echo -e "${GREEN}>>> O'rnatish yakunlandi!${NC}"
echo -e "${GREEN}>>> Botni ishga tushirish uchun: source venv/bin/activate && python3 main.py${NC}"
echo -e "${GREEN}>>> Maslahat: Doimiy ishlashi uchun 'screen' yoki 'systemd' dan foydalaning.${NC}"
