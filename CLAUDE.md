# TezEmojiBot — CLAUDE.md

Telegram Premium emoji/stiker yuklab olish boti. Python 3.12, aiogram 3.27, asyncpg, arq + Redis, PostgreSQL.

## 🛠 Asosiy buyruqlar (Makefile)

- **O'rnatish:** `make install-dev` (venv + barcha bog'liqliklar)
- **Ishga tushirish (Local):** `make dev` | `make worker`
- **Testlar:** `make test` (Barcha 425 ta test) | `make coverage` (min 60%)
- **Sifat:** `make lint` (Ruff) | `make fmt` (Formatlash) | `make check` (Lint + Test)
- **Deployment:** `make deploy` (Birinchi marta) | `make restart` (Yangilash) | `make stop`
- **Loglar:** `make logs bot` | `make logs worker`
- **DB:** `make migrate` (Alembic) | `make migrate-test`

## 📁 Loyiha tuzilmasi

```
src/tezemoji/
├── config/settings.py          # Pydantic-settings (BOT_TOKEN, DSNlar)
├── infrastructure/
│   ├── db/repositories/        # user, cache, premium, analytics, broadcast
│   └── queue/arq_config.py        # arq queue configuration
├── modules/
│   ├── shared/texts.py         # i18n loader (JSON fayllarni o'qiydi)
│   ├── admin/application/      # Admin mantiqi va broadcast
│   └── processing/application/ # Stiker konvertatsiya mantiqi
├── presentation/bot/           # aiogram handlerlar va middlewarelar
└── runtime/                    # bot_app.py, arq worker tasks, internal_api
locales/                        # uz.json, ru.json, en.json, tr.json
deploy/                         # Deployment skriptlari (restart, stop, logs)
scripts/                        # CI/CD, migrate, clean, coverage skriptlari
```

## 🌍 Localization (i18n)

- Barcha foydalanuvchi matnlari `locales/*.json` fayllarida saqlanadi.
- Kod ichida matn olish: `from tezemoji.modules.shared.texts import get_text`
- Ishlatish: `get_text("welcome", lang="uz", bot_username="@bot")`
- Yangi til qo'shish: `locales/` ichiga yangi JSON fayl tashlash va botni restart qilish.

## 💾 Ma'lumotlar bazasi va Kesh

- **PostgreSQL (5433):** Foydalanuvchilar, yuklashlar, referallar va promo-kodlar.
- **Redis (6379):** FSM, Throttling, Ban-cache va arq queue.
- **Alembic:** Barcha schema o'zgarishlari migratsiya fayllari orqali amalga oshiriladi (`make migrate`).

## ⚙️ arq Tasklar (worker: `runtime/arq_worker.py`)

- `process_sticker_job`: Emojini turli formatlarga konvertatsiya qilish.
- `process_video_job`: Video stikerlarni tayyorlash.
- `execute_segmented_broadcast_job`: Segmentli broadcast (qayta ishga tushganda qayta yubormaydi).
- `dispatch_scheduled_broadcasts_job`: Rejalashtirilgan xabarlarni yuborish (cron, har daqiqada).
- **MUHIM:** Tasklar DB va Redis lifecycle'ni worker `on_startup`/`on_shutdown` orqali boshqaradi; task ichida `init_db()` chaqirmang.

## 📏 Kodlash standartlari

- **Tiplash:** Barcha funksiyalar uchun Type Hints majburiy.
- **Linter:** `ruff` orqali tekshirish (line-length: 100).
- **Async:** Iloji boricha bloklovchi (blocking) operatsiyalardan qochish, kerak bo'lsa `run_in_executor` ishlatish.
- **Logs:** `loguru` dan foydalanish, muhim xatolarni `logger.exception` bilan qayd etish.
