# Contributing to TezEmojiBot

Yangi dasturchilar uchun to'liq onboarding yo'riqnomasi.

---

## Tezkor navigatsiya

- [Talablar](#1-talablar)
- [Local muhit sozlash](#2-local-muhit-sozlash-5-qadam)
- [Arxitektura xaritasi](#3-arxitektura-xaritasi)
- [Kod qo'shish qoidalari](#4-kod-qo'shish-qoidalari)
- [Test yozish](#5-test-yozish)
- [Deploy jarayoni](#6-deploy-jarayoni)
- [Foydali buyruqlar](#7-foydali-buyruqlar)

---

## 1. Talablar

| Dastur | Versiya | O'rnatish |
|--------|---------|-----------|
| Python | 3.12+ | `sudo apt install python3.12` |
| FFmpeg | 4.x+ | `sudo apt install ffmpeg` |
| libcairo2 | istalgan | `sudo apt install libcairo2-dev pkg-config python3-dev` |
| PostgreSQL | 14+ | lokal yoki Docker |
| Redis | 7+ | lokal yoki Docker |
| Docker | istalgan | faqat Vault/Jaeger uchun |

---

## 2. Local muhit sozlash (5 qadam)

### Qadam 1 — Reponi klonlash va bog'liqliklarni o'rnatish

```bash
git clone https://github.com/menarzullayev/TezEmojiBot.git
cd TezEmojiBot
make install-dev
```

Bu buyruq Python virtual muhitini yaratadi (`venv/`) va barcha dev toollarni o'rnatadi.

### Qadam 2 — `.env` faylini sozlash

```bash
cp .env.example .env
```

Keyin `.env` faylida quyidagilarni to'ldiring:

```env
BOT_TOKEN=<@BotFather dan olingan token>
ADMIN_IDS=<sizning Telegram user ID>
POSTGRES_DSN=postgresql://postgres:password@localhost:5433/tezemojibot
REDIS_HOST=localhost
REDIS_PORT=6379
```

> **Bot token olish:** [@BotFather](https://t.me/BotFather) → `/newbot`
> **User ID olish:** [@userinfobot](https://t.me/userinfobot)

### Qadam 3 — Ma'lumotlar bazasini tayyorlash

```bash
# Migratsiyalarni ishga tushirish
make migrate
```

Agar PostgreSQL lokal bo'lmasa, Docker orqali:

```bash
docker run -d \
  --name tezemojibot-postgres \
  -e POSTGRES_PASSWORD=password \
  -e POSTGRES_DB=tezemojibot \
  -p 5433:5432 \
  postgres:16-alpine
```

### Qadam 4 — Preflight tekshiruv

```bash
make preflight
```

Bu DB ulanishi, Redis, muhit o'zgaruvchilari va FFmpeg mavjudligini tekshiradi.

### Qadam 5 — Botni ishga tushirish

Uchta alohida terminal oynasida:

```bash
# Terminal 1 — Bot
make dev

# Terminal 2 — Celery worker (konvertatsiya tasklari)
make worker

# Terminal 3 — Celery beat (rejalashtirilgan tasklar)
make beat
```

Hammasi ishlayotgan bo'lsa, Telegram'da botga `/start` yuboring.

---

## 3. Arxitektura xaritasi

```
src/tezemoji/
│
├── domain/                     # Biznes qoidalari — tashqi bog'liqlik yo'q
│   ├── entities/               #   User, Subscription — aggregate rootlar
│   ├── events.py               #   Domain eventlar (frozen dataclass)
│   ├── value_objects.py        #   Language, SupportedFormat, PromoCode...
│   └── exceptions.py           #   DomainError va hosilalari
│
├── infrastructure/             # Tashqi tizimlar bilan ishlash
│   ├── db/repositories/        #   PostgreSQL (asyncpg)
│   ├── events/                 #   EventBus (async pub/sub)
│   ├── resilience/             #   Circuit Breaker, Retry
│   ├── secrets/                #   HashiCorp Vault client
│   ├── idempotency/            #   Takroriy so'rovlarni bloklash (Redis)
│   ├── api/                    #   Public API Gateway (port 8080)
│   │   ├── v1/routes.py        #     GET /api/v1/health|stats|users
│   │   └── v2/routes.py        #     GET /api/v2/health|stats|users (kengaytirilgan)
│   ├── observability/          #   Prometheus metrikalar, Jaeger tracing
│   └── queue/celery_app.py     #   Celery konfiguratsiyasi
│
├── modules/                    # Biznes modullari (DDD bo'limlari)
│   ├── users/application/      #   Foydalanuvchi ro'yxatga olish, referal
│   ├── premium/application/    #   To'lov, promo kod, limit tekshiruv
│   ├── admin/application/      #   Broadcast, ban/unban, statistika
│   └── processing/             #   Stiker konvertatsiya mantiqi
│       ├── application/        #     Biznes logika
│       └── infrastructure/     #     FFmpeg, lottie wrappers
│
├── presentation/bot/           # Telegram interfeys qatlami
│   ├── handlers/               #   aiogram message/callback handlerlari
│   │   ├── user.py             #     Asosiy foydalanuvchi oqimi
│   │   ├── premium.py          #     To'lov va premium
│   │   └── admin.py            #     Admin buyruqlar
│   └── middleware/             #   Ban, throttling, tracing, DI container
│
├── runtime/                    # Ishga tushirish nuqtalari
│   ├── bot_app.py              #   Asosiy startup: Vault → DB → EventBus → polling
│   ├── tasks.py                #   Celery tasklari (konvertatsiya, broadcast)
│   └── internal_api.py         #   Internal HTTP server (port 9091, /metrics /health)
│
└── config/settings.py          # Pydantic-settings: .env + Vault
```

### So'rov hayot tsikli

```
Telegram → aiogram → Middleware (Ban → Throttle → Tracing)
         → Handler → Service (biznes logika)
                   → Repository (DB/Redis)
                   → EventBus.publish(DomainEvent)
                             → Handlers (metrics, cache, notification)
         → Celery task (og'ir konvertatsiya) → Worker process
```

---

## 4. Kod qo'shish qoidalari

### Qayerga nima yoziladi

| Nima qo'shmoqchisiz | Qayerga |
|---------------------|---------|
| Yangi Telegram buyruq | `presentation/bot/handlers/` |
| DB dan ma'lumot olish | `infrastructure/db/repositories/` |
| Biznes qoidasi (limit, tekshiruv) | `modules/<modul>/application/` |
| Domain concept (yangi event/entity) | `domain/` |
| Tashqi servis (API, webhook) | `infrastructure/` |

### Majburiy qoidalar

```python
# ✅ To'g'ri — type hints majburiy
async def get_user_stats(user_id: int) -> dict:
    ...

# ❌ Xato — type hints yo'q
async def get_user_stats(user_id):
    ...
```

```python
# ✅ To'g'ri — loguru ishlatish
from loguru import logger
logger.info("User {} registered", user_id)

# ❌ Xato — print() ishlatmang
print(f"User {user_id} registered")
```

- Barcha handler funksiyalar `async def` bo'lishi shart
- Bloklovchi operatsiyalar uchun `asyncio.get_event_loop().run_in_executor()` ishlatish
- Matnlar doim `locales/*.json` da, kod ichida emas
- Yangi DB ustun → albatta Alembic migratsiyasi

### Commit format

```
feat: yangi imkoniyat qo'shish
fix: xatolikni tuzatish
refactor: kod tuzilmasini yaxshilash
test: test qo'shish yoki o'zgartirish
docs: hujjat yangilash
```

---

## 5. Test yozish

### Fayl joylashuvi

```
tests/
├── unit/           # Tashqi bog'liqliksiz tezkor testlar
├── integration/    # DB/Redis bilan birgalikda
└── e2e/            # To'liq oqim (handler → DB → response)
```

### Unit test namunasi

```python
# tests/unit/test_myfeature.py
import pytest
from unittest.mock import AsyncMock, patch

class TestMyFeature:
    @pytest.mark.asyncio
    async def test_happy_path(self):
        # 1. Mock tashqi bog'liqliklar
        mock_repo = AsyncMock()
        mock_repo.get_user.return_value = {"user_id": 1, "lang": "uz"}

        # 2. Funksiyani chaqirish
        with patch("tezemoji.modules.users.application.user_service.user_repository", mock_repo):
            result = await some_function(user_id=1)

        # 3. Natijani tekshirish
        assert result["lang"] == "uz"
        mock_repo.get_user.assert_awaited_once_with(1)

    @pytest.mark.asyncio
    async def test_error_case(self):
        mock_repo = AsyncMock()
        mock_repo.get_user.side_effect = Exception("DB down")

        with patch("tezemoji.modules.users.application.user_service.user_repository", mock_repo):
            # Xato holat ham tekshirilishi kerak
            with pytest.raises(Exception):
                await some_function(user_id=1)
```

### Testlarni ishga tushirish

```bash
make test           # barcha testlar
make test-unit      # faqat unit testlar (tez)
make coverage       # qamrov hisoboti (minimum 60%)
```

### Conftest fixtures

`tests/conftest.py` da tayyor fixture'lar mavjud:

```python
mock_bot        # aiogram Bot mock
mock_redis      # Redis AsyncMock
mock_db_conn    # asyncpg Connection mock
patch_db_session  # DB session patcher
```

---

## 6. Deploy jarayoni

### Birinchi marta (server sozlash)

```bash
make deploy
```

Bu buyruq: bog'liqliklarni o'rnatadi, migratsiya qiladi, systemd servislarini sozlaydi.

### Kod yangilash

```bash
git pull origin main
make restart
```

`make restart` = migratsiya + barcha servislarni qayta ishga tushirish.

### Servis holatlari

```bash
make logs bot     # bot loglari
make logs worker  # Celery worker loglari
make logs beat    # beat scheduler loglari
```

### Rollback

```bash
git checkout <oldingi_commit>
make restart
```

Batafsil: [docs/ROLLBACK.md](docs/ROLLBACK.md)

---

## 7. Foydali buyruqlar

```bash
make help           # barcha buyruqlar ro'yxati
make preflight      # DB/Redis/env tekshiruv
make lint           # Ruff linter
make fmt            # kodni formatlash
make check          # lint + testlar (PRdan oldin)
make migrate        # DB migratsiyasi
make clean          # kesh va temp fayllarni tozalash
make release-check  # release tayyorligini tekshirish
```

### Monitoring

| Servis | URL | Nima ko'rsatadi |
|--------|-----|-----------------|
| Grafana | `http://server:3000` | Dashboard, metrikalar |
| Prometheus | `http://server:9090` | Xom metrikalar |
| Jaeger | `http://server:16686` | Distributed tracing |
| Bot metrics | `http://server:9091/metrics` | Bot Prometheus endpoint |
| API Gateway | `http://server:8080/api/v2/health` | Servis holati |

### Vault (secret management)

```bash
# Secretlarni ko'rish
docker exec -e VAULT_ADDR=http://127.0.0.1:8200 \
            -e VAULT_TOKEN=<token> \
            vault-tezemojibot vault kv get secret/tezemojibot

# Secret yangilash
docker exec -e VAULT_ADDR=http://127.0.0.1:8200 \
            -e VAULT_TOKEN=<token> \
            vault-tezemojibot vault kv put secret/tezemojibot \
            BOT_TOKEN=<yangi_token>
# Bot 60 soniyada o'zi yangilaydi — restart shart emas
```

---

## Yordam kerakmi?

- Xatolik topsangiz — [GitHub Issues](https://github.com/menarzullayev/TezEmojiBot/issues)
- Arxitektura haqida savol — [CHANGELOG.md](CHANGELOG.md) yoki [docs/](docs/) papka
