# TezEmojiBot — CLAUDE.md

Telegram Premium emoji/stiker yuklab olish boti. Python 3.12, aiogram 3.27, asyncpg, Celery + Redis, PostgreSQL.

## Loyiha tuzilmasi

```
src/tezemoji/
├── config/settings.py          # Barcha sozlamalar (BOT_TOKEN, ADMIN_IDS, DSNlar)
├── infrastructure/
│   ├── db/core.py              # init_db() / close_db() / db_session() — asyncpg pool
│   ├── db/repositories/        # user_, cache_, premium_, analytics_, broadcast_repository
│   └── queue/celery_app.py     # Celery app, beat_schedule (60s dispatch)
├── modules/
│   ├── admin/application/admin_service.py   # Admin logika, broadcast, ban/unban
│   ├── processing/application/              # Stiker konvertatsiya va yuborish
│   ├── premium/application/                 # Premium, promo, limit tekshiruv
│   └── users/application/user_service.py   # Foydalanuvchi profil, statistika
├── presentation/bot/
│   ├── handlers/admin.py       # /broadcast, /ban, /unban, /user, /server, /schedbroadcast
│   ├── handlers/user.py        # Stiker, emoji, /stats, /history, /format, /lang
│   ├── handlers/premium.py     # /premium, /promo, /givepremium
│   ├── middleware/ban_check.py # BanCheckMiddleware — Redis kesh 60s TTL
│   └── middleware/throttling.py# ThrottlingMiddleware — rate_limit=1.0s
└── runtime/
    ├── bot_app.py              # Bot ishga tushirish, middleware/router ro'yxatga olish
    ├── tasks.py                # Celery tasklar: process_sticker, process_video, dispatch_broadcasts
    └── internal_api.py         # /health, /ready endpoint (aiohttp)
```

## Ma'lumotlar bazasi (PostgreSQL 5433)

```sql
users(user_id PK, username, first_name, lang, preferred_format,
      created_at, is_premium, premium_expires_at,
      is_banned, ban_reason, banned_at, banned_by)
cached_files(emoji_id, format, file_id, created_at)  -- UNIQUE(emoji_id, format)
file_cache(unique_id PK, file_id, set_name)           -- Telegram file_id saqlash
downloads(id, user_id, emoji_id, format, file_size, downloaded_at)
stats(emoji_id PK, use_count)
referrals(referrer_id, referee_id UNIQUE)
premium_subscriptions(id, user_id, activated_at, expires_at, months, activated_by)
promo_codes(code UNIQUE, months, max_uses, current_uses, created_by, is_active)
promo_uses(code, user_id, used_at)  -- UNIQUE(code, user_id)
scheduled_broadcasts(id, created_by, scheduled_at, status, payload JSONB,
                     sent_count, failed_count, created_at, started_at, completed_at)
```

## Redis (port 6379, pass: DaDV98zLUN)

- `cache:{emoji_id}:{fmt}` — Telegram file_id, TTL 7 kun
- `proc_lock:{sticker_id}:{fmt}` — Celery task duplikat oldini olish, TTL 120s
- `ban:{user_id}` — BanCheckMiddleware kesh, "1"/"0", TTL 60s
- `batch:{uuid}` — Ko'p emoji batch ma'lumoti, TTL 3600s
- `throttle:{user_id}` — Rate limiting

## Celery

- Worker: `celery -A tezemoji.infrastructure.queue.celery_app worker`
- Beat: `celery -A tezemoji.infrastructure.queue.celery_app beat`
- Tasklar: `process_sticker_task`, `process_video_to_webm_task`, `dispatch_scheduled_broadcasts_task`
- **MUHIM:** Celery worker `init_db()` ni o'zi chaqirmaydi — har bir async task boshida `await init_db()`, oxirida `await close_db()` chaqirish SHART.

## Broadcast payload formati (JSONB)

```python
{"type": "text"|"photo"|"video", "text": str, "file_id": str|None,
 "entities": [{"type":..., "offset":..., "length":..., "custom_emoji_id":...}],
 "buttons": [{"text": str, "url": str}]}
```
Entities offset — `/broadcast ` prefiksi uzunligiga kamaytiriladi.

## Muhim qoidalar

- `db_session()` — `assert pool is not None` — pool yo'q bo'lsa `AssertionError` chiqaradi
- `cache_repository.save_cached_file()` DB dan boshlaydi → exception bo'lsa Redis ham yozilmaydi
- `send_processed_files()` ichida exception `logger.error(...)` bilan jimgina yutiladi
- `BanCheckMiddleware` ADMIN_IDS ni o'tkazib yuboradi, oddiy userlarga Redis dan tekshiradi
- Broadcast inline yo'l `/broadcast matn` — entities offset adjustment kerak (re.match r'/broadcast\s*')
- FSM broadcast yo'l — `/broadcast` yolg'iz → `BroadcastStates.waiting_content`

## Servislar (systemd)

```
tezemojibot          — main bot (bot_app.py)
tezemojibot_worker   — Celery worker
tezemojibot_beat     — Celery beat (60s schedule)
```

Restart: `./deploy/restart.sh` | Stop: `./deploy/stop.sh` | Logs: `./deploy/logs.sh [bot|worker|beat]`
Deploy: `./deploy/deploy.sh` — yangi serverda birinchi o'rnatish
Tozalash: `./clean.sh` — __pycache__, .pyc, test artifaktlar

## Testlar

```bash
venv/bin/pytest --tb=short -q          # Barcha testlar (425 ta)
bash scripts/coverage.sh --ci          # Coverage ≥60% bo'lishi shart
```

Pre-push hook avtomatik testlar o'tkazadi. Coverage 60% dan pastga tushsa push bloklanadi.

## Stack versiyalari

Python 3.12 | aiogram 3.27 | asyncpg | Celery 5 | Redis asyncio | pydantic-settings
PostgreSQL (K3s, port 5433) | Redis (Docker, port 6379) | prometheus-client | aiohttp
