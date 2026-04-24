# 🚀 TezEmojiBot v2.0 — Telegram Premium Emoji Downloader

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-blue?style=for-the-badge&logo=python" />
  <img src="https://img.shields.io/badge/aiogram-3.x-green?style=for-the-badge" />
  <img src="https://img.shields.io/badge/FFmpeg-required-red?style=for-the-badge&logo=ffmpeg" />
  <img src="https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge" />
</p>

**TezEmojiBot** — premium Telegram animatsiyali emojilarni va stikerlarni bir necha formatda (**TGS, GIF, WebP, MP4, ZIP**) yuklab oladigan professional Telegram bot.

Bot **ikkala** formatlarga to'liq qo'llab-quvvatlaydi:
- 🎞 **TGS** — Lottie animatsiya (klassik stiker)
- 📹 **WebM** — video stiker (yangi format)

---

## ✨ Imkoniyatlar

| Funksiya | Tavsif |
|---|---|
| 🎯 **Ko'p formatli eksport** | TGS → GIF, WebP, MP4 konvertatsiya |
| 📹 **WebM qo'llab-quvvatlash** | Video stikerlar to'g'ridan-to'g'ri yuboriladi |
| 📦 **ZIP arxiv** | Har bir emoji uchun TGS+JSON yoki WebM arxivi |
| 🎁 **To'liq pack yuklovchi** | Butun stiker to'plamni (50 tagacha) ZIP da yuklab olish |
| 🛡 **Navbat tizimi** | `asyncio.Semaphore` — bir vaqtda 5 ta parallel render |
| 🔒 **Izolyatsiya** | Har bir so'rov UUID-papkada, Race Condition yo'q |
| 🏷 **Avtomatik brending** | Barcha fayllar `@TezEmojiBot` belgisi bilan |
| 📊 **Admin panel** | Foydalanuvchilar statistikasi va eng mashhur emojilar |
| 📢 **Broadcast** | Barcha foydalanuvchilarga xabar yuborish |

---

## 🛠 Tizim talablari

| Dastur | Versiya | Vazifasi |
|---|---|---|
| **Python** | 3.9+ (tavsiya: 3.12) | Asosiy runtime |
| **FFmpeg** | 4.x+ | MP4 renderlash |
| **libcairo2** | istalgan | Grafik kutubxona (WebP uchun) |

Ubuntu/Debian da o'rnatish:
```bash
sudo apt install ffmpeg libcairo2-dev pkg-config python3-dev
```

---

## 📦 O'rnatish

### 0. Environment namunasi

```bash
cp .env.example .env
```

### 1. Repozitoriyani klonlash

```bash
git clone https://github.com/menarzullayev/TezEmojiBot.git
cd TezEmojiBot
```

### 2. Virtual muhit yaratish

Agar `.projects/bots/.venv` umumiy muhitdan foydalanmoqchi bo'lsangiz (tavsiya):
```bash
# Umumiy .venv dan foydalanish
/home/faceid/.projects/bots/.venv/bin/pip install -r requirements.txt
```

Yoki alohida muhit yaratish:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Sozlamalarni kiritish

`.env` faylini oching va kamida quyidagilarni to'ldiring:

```env
# Telegram Bot Token (BotFather dan olinadi)
BOT_TOKEN=YOUR_BOT_TOKEN_HERE

# Admin ID lar ro'yxati (vergul bilan ajratiladi)
ADMIN_IDS=YOUR_TELEGRAM_ID
```

Bot tokenini olish uchun: [@BotFather](https://t.me/BotFather) → `/newbot`  
Telegram ID ni bilish uchun: [@userinfobot](https://t.me/userinfobot)

---

## 🚀 Ishga tushirish

### Oddiy (test uchun)
```bash
/home/faceid/.projects/bots/.venv/bin/python -m tezemoji.cli run-bot
```

### Systemd servisi orqali (production — tavsiya)

#### 1. Servis faylini yaratish
```bash
sudo nano /etc/systemd/system/tezemojibot.service
```

Quyidagi tarkibni kiriting:
```ini
[Unit]
Description=TezEmojiBot - Telegram Premium Emoji Downloader
After=network.target

[Service]
Type=simple
User=faceid
Group=faceid
WorkingDirectory=/home/faceid/.projects/bots/TezEmojiBot
ExecStart=/home/faceid/.projects/bots/.venv/bin/python -m tezemoji.cli run-bot
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=tezemojibot
LimitNOFILE=65536

[Install]
WantedBy=multi-user.target
```

#### 2. Servisi yoqish va ishga tushirish
```bash
sudo systemctl daemon-reload
sudo systemctl enable tezemojibot   # Server qayta ishganda avtomatik yursin
sudo systemctl start tezemojibot    # Hozir ishga tushirish
sudo systemctl status tezemojibot   # Holat tekshirish
```

#### 3. Foydali buyruqlar

| Buyruq | Vazifasi |
|---|---|
| `sudo systemctl status tezemojibot` | Holat va so'nggi loglar |
| `sudo systemctl restart tezemojibot` | Qayta ishga tushirish |
| `sudo systemctl stop tezemojibot` | To'xtatish |
| `journalctl -u tezemojibot -f` | Real-time loglarni kuzatish |
| `journalctl -u tezemojibot -n 50` | So'nggi 50 qator log |

## 🧱 Migrations

```bash
./scripts/migrate.sh
```

## ✅ Preflight

```bash
./scripts/preflight.sh
```

---

## 📂 Loyiha tuzilishi

```
TezEmojiBot/
├── src/tezemoji/        # Canonical source tree
│   ├── config/          # Sozlamalar va runtime config
│   ├── domain/          # Domain entities va events
│   ├── infrastructure/  # DB, observability, queue, API, secrets
│   ├── modules/         # Premium, processing, admin, users, shared logic
│   ├── presentation/    # Telegram handler va middleware qatlamlari
│   └── runtime/         # Bot, worker va internal API entrypoint logic
├── tests/               # Unit / integration / e2e testlar
├── monitoring/          # Prometheus + Grafana assets
├── scripts/             # Ops va validation scriptlar
├── src/tezemoji/cli.py  # Unified process CLI
└── tezemoji/__init__.py # Minimal shim for repo-root CLI imports
```

`src/tezemoji/` yagona canonical source hisoblanadi. Root-level flat modullar
(`handlers/`, `middleware/`, `utils/`, `db/`) hamda vaqtinchalik `tezemoji.legacy.*`
compatibility qatlami olib tashlangan. Yangi kod faqat canonical modul yo'llaridan
foydalanishi kerak.

Asosiy ishga tushirish interfeysi:
```bash
python -m tezemoji.cli run-bot
python -m tezemoji.cli run-worker
python -m tezemoji.cli run-beat
python -m tezemoji.cli run-api
```

---

## 🔧 Ishlash logikasi

### Fayl turi aniqlash (Magic Bytes)
Bot kelgan fayln **magic bytes** orqali aniqlanadi:
- `\x1f\x8b` (Gzip) → **TGS** (Lottie animatsiya) — to'liq konvertatsiya
- Boshqa → **WebM** (video stiker) — to'g'ridan-to'g'ri yuborish

### TGS konvertatsiya pipeline:
```
TGS (yuklab olindi)
  ├─→ JSON (gzip ochildi)     + ZIP arxivi
  ├─→ GIF  (rlottie orqali)
  ├─→ WebP (rlottie orqali)
  └─→ MP4  (rlottie + imageio + libx264)
```

### Pack yuklash:
```
Stiker to'plami (50 tagacha)
  └─→ Har bir stiker .tgs/webm sifatida ZIP ga yoziladi
        └─→ Tayyor ZIP fayl foydalanuvchiga yuboriladi
```

---

## 🧩 Kutubxonalar

| Kutubxona | Versiya | Vazifasi |
|---|---|---|
| `aiogram` | 3.x | Telegram Bot framework |
| `rlottie-python` | 1.3.x | TGS → kadrlar (frames) |
| `imageio` | 2.x | Kadrlardan MP4 yaratish |
| `imageio-ffmpeg` | — | FFmpeg backend |
| `Pillow` | 12.x | Rasm qayta ishlash |
| `numpy` | 2.x | Frame bufferlar bilan ishlash |
| `aiohttp` | 3.x | Asinxron HTTP |

---

## 📊 Admin buyruqlari

| Buyruq | Vazifasi |
|---|---|
| `/stats` | Umumiy foydalanuvchilar soni va top emojilar |
| `/broadcast <matn>` | Barcha foydalanuvchilarga xabar yuborish |

> **Eslatma:** Admin buyruqlari faqat `.env` ichidagi `ADMIN_IDS` ga kiritilgan ID lar uchun ishlaydi.

---

## 📄 Litsenziya

MIT License — o'quv va tijoriy maqsadlarda bemalol foydalanish mumkin.

---

<p align="center">
  Tayyorladi: <a href="https://t.me/menarzullayev">Narzullayev.me</a> &nbsp;|&nbsp;
  Bot: <a href="https://t.me/TezEmojiBot">@TezEmojiBot</a>
</p>
