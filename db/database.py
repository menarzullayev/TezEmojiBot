from contextlib import asynccontextmanager
from datetime import datetime

import asyncpg
from loguru import logger

import config

_pool: asyncpg.Pool | None = None


@asynccontextmanager
async def db_session():
    assert _pool is not None, "Database not initialized"
    async with _pool.acquire() as conn:
        yield conn


async def init_db():
    global _pool
    _pool = await asyncpg.create_pool(
        dsn=config.POSTGRES_DSN,
        min_size=2,
        max_size=15,
        command_timeout=10,
    )

    async with _pool.acquire() as conn:
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id          BIGINT PRIMARY KEY,
                joined_at        TIMESTAMP,
                language         TEXT    DEFAULT 'uz',
                username         TEXT,
                first_name       TEXT,
                last_active      TIMESTAMP,
                total_downloads  INTEGER DEFAULT 0,
                preferred_format TEXT    DEFAULT NULL,
                referral_count   INTEGER DEFAULT 0
            )
        ''')
        # Migrate: add columns if they didn't exist yet
        for col, definition in [
            ("preferred_format", "TEXT DEFAULT NULL"),
            ("referral_count",   "INTEGER DEFAULT 0"),
        ]:
            await conn.execute(
                f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {col} {definition}"
            )

        await conn.execute('''
            CREATE TABLE IF NOT EXISTS stats (
                emoji_id  TEXT PRIMARY KEY,
                use_count INTEGER DEFAULT 0
            )
        ''')

        await conn.execute('''
            CREATE TABLE IF NOT EXISTS file_cache (
                unique_id TEXT PRIMARY KEY,
                file_id   TEXT,
                set_name  TEXT
            )
        ''')

        await conn.execute('''
            CREATE TABLE IF NOT EXISTS emoji_cache (
                emoji_id  TEXT PRIMARY KEY,
                set_name  TEXT,
                file_type TEXT,
                cached_at TIMESTAMP
            )
        ''')

        await conn.execute('''
            CREATE TABLE IF NOT EXISTS downloads (
                id         BIGSERIAL PRIMARY KEY,
                user_id    BIGINT,
                emoji_id   TEXT,
                format     TEXT,
                file_size  INTEGER,
                created_at TIMESTAMP
            )
        ''')

        await conn.execute('''
            CREATE TABLE IF NOT EXISTS cached_files (
                emoji_id   TEXT,
                format     TEXT,
                file_id    TEXT,
                created_at TIMESTAMP,
                PRIMARY KEY (emoji_id, format)
            )
        ''')

        await conn.execute('''
            CREATE TABLE IF NOT EXISTS referrals (
                id          BIGSERIAL PRIMARY KEY,
                referrer_id BIGINT NOT NULL,
                referee_id  BIGINT NOT NULL UNIQUE,
                created_at  TIMESTAMP
            )
        ''')

    logger.info("🗄 PostgreSQL Ma'lumotlar bazasi tayyorlandi ✅")


# ─── Caching Logic (Redis + PostgreSQL) ──────────────────────────────────────

async def get_cached_file(emoji_id, format_name):
    redis_key = f"cache:{emoji_id}:{format_name}"

    try:
        cached_id = await config.redis_client.get(redis_key)
        if cached_id:
            logger.debug("⚡ Redis Cache Hit: {}:{}", emoji_id, format_name)
            await log_cache_stat("hits")
            return cached_id
    except Exception as e:
        logger.error("Redis error: {}", e)

    async with db_session() as conn:
        row = await conn.fetchrow(
            'SELECT file_id FROM cached_files WHERE emoji_id = $1 AND format = $2',
            emoji_id, format_name
        )
        if row:
            file_id = row["file_id"]
            logger.debug("📂 DB Cache Hit: {}:{}", emoji_id, format_name)
            try:
                await config.redis_client.setex(redis_key, config.CACHE_TTL, file_id)
            except Exception:
                pass
            await log_cache_stat("hits")
            return file_id

    await log_cache_stat("misses")
    return None


async def save_to_cache(emoji_id, format_name, file_id):
    redis_key = f"cache:{emoji_id}:{format_name}"

    async with db_session() as conn:
        await conn.execute('''
            INSERT INTO cached_files (emoji_id, format, file_id, created_at)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT (emoji_id, format) DO UPDATE SET
                file_id = EXCLUDED.file_id,
                created_at = EXCLUDED.created_at
        ''', emoji_id, format_name, file_id, datetime.now())

    try:
        await config.redis_client.setex(redis_key, config.CACHE_TTL, file_id)
    except Exception as e:
        logger.error("Redis save error: {}", e)

    logger.debug("💾 Cached: {}:{}", emoji_id, format_name)


async def log_cache_stat(stat_type: str):
    async with db_session() as conn:
        await conn.execute('''
            INSERT INTO stats (emoji_id, use_count)
            VALUES ($1, 1)
            ON CONFLICT (emoji_id) DO UPDATE SET use_count = stats.use_count + 1
        ''', f"cache_{stat_type}")


async def clear_cache():
    async with db_session() as conn:
        await conn.execute('DELETE FROM cached_files')
    try:
        keys = await config.redis_client.keys("cache:*")
        if keys:
            await config.redis_client.delete(*keys)
    except Exception:
        pass
    logger.warning("🧹 Kesh toliq tozalandi!")


async def delete_from_cache(emoji_id, format_name):
    async with db_session() as conn:
        await conn.execute(
            'DELETE FROM cached_files WHERE emoji_id = $1 AND format = $2',
            emoji_id, format_name
        )
    try:
        await config.redis_client.delete(f"cache:{emoji_id}:{format_name}")
    except Exception:
        pass
    logger.info("🗑 Keshdan o'chirildi (invalid file_id): {}:{}", emoji_id, format_name)


# ─── User Functions ───────────────────────────────────────────────────────────

async def add_user(user_id, username=None, first_name=None):
    now = datetime.now()
    async with db_session() as conn:
        await conn.execute('''
            INSERT INTO users (user_id, joined_at, username, first_name, last_active)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (user_id) DO UPDATE SET
                username    = EXCLUDED.username,
                first_name  = EXCLUDED.first_name,
                last_active = EXCLUDED.last_active
        ''', user_id, now, username, first_name, now)


async def get_user_lang(user_id):
    async with db_session() as conn:
        row = await conn.fetchrow(
            'SELECT language FROM users WHERE user_id = $1', user_id
        )
        return row["language"] if row else config.DEFAULT_LANG


async def user_exists(user_id):
    async with db_session() as conn:
        row = await conn.fetchrow(
            'SELECT 1 FROM users WHERE user_id = $1', user_id
        )
        return row is not None


async def set_user_lang(user_id, lang):
    async with db_session() as conn:
        await conn.execute(
            'UPDATE users SET language = $1 WHERE user_id = $2', lang, user_id
        )


async def get_preferred_format(user_id: int) -> str | None:
    async with db_session() as conn:
        row = await conn.fetchrow(
            'SELECT preferred_format FROM users WHERE user_id = $1', user_id
        )
        return row["preferred_format"] if row else None


async def set_preferred_format(user_id: int, fmt: str | None):
    async with db_session() as conn:
        await conn.execute(
            'UPDATE users SET preferred_format = $1 WHERE user_id = $2', fmt, user_id
        )


# ─── Emoji & File Stats ───────────────────────────────────────────────────────

async def log_emoji_usage(emoji_id):
    async with db_session() as conn:
        await conn.execute('''
            INSERT INTO stats (emoji_id, use_count)
            VALUES ($1, 1)
            ON CONFLICT (emoji_id) DO UPDATE SET use_count = stats.use_count + 1
        ''', emoji_id)


async def save_file_id(unique_id, file_id, set_name=None):
    async with db_session() as conn:
        await conn.execute('''
            INSERT INTO file_cache (unique_id, file_id, set_name)
            VALUES ($1, $2, $3)
            ON CONFLICT (unique_id) DO UPDATE SET
                file_id  = EXCLUDED.file_id,
                set_name = EXCLUDED.set_name
        ''', unique_id, file_id, set_name)


async def get_file_info(unique_id):
    async with db_session() as conn:
        row = await conn.fetchrow(
            'SELECT file_id, set_name FROM file_cache WHERE unique_id = $1', unique_id
        )
        return (row["file_id"], row["set_name"]) if row else (None, None)


# ─── Download Logging ─────────────────────────────────────────────────────────

async def log_download(user_id, emoji_id, format_name, file_size):
    async with db_session() as conn:
        await conn.execute('''
            INSERT INTO downloads (user_id, emoji_id, format, file_size, created_at)
            VALUES ($1, $2, $3, $4, $5)
        ''', user_id, emoji_id, format_name, file_size, datetime.now())
        await conn.execute(
            'UPDATE users SET total_downloads = total_downloads + 1 WHERE user_id = $1',
            user_id
        )


async def get_user_history(user_id: int, limit: int = 10) -> list[dict]:
    async with db_session() as conn:
        rows = await conn.fetch(
            'SELECT emoji_id, format, file_size, created_at FROM downloads '
            'WHERE user_id = $1 ORDER BY created_at DESC LIMIT $2',
            user_id, limit
        )
        return [dict(r) for r in rows]


async def get_user_stats(user_id: int) -> dict:
    async with db_session() as conn:
        user = await conn.fetchrow(
            'SELECT total_downloads, joined_at, preferred_format, referral_count FROM users WHERE user_id = $1',
            user_id
        )
        fmt_rows = await conn.fetch(
            'SELECT format, COUNT(*) AS cnt FROM downloads WHERE user_id = $1 GROUP BY format ORDER BY cnt DESC',
            user_id
        )
        return {
            "total_downloads": user["total_downloads"] if user else 0,
            "joined_at": user["joined_at"] if user else None,
            "preferred_format": user["preferred_format"] if user else None,
            "referral_count": user["referral_count"] if user else 0,
            "formats": [(r["format"], r["cnt"]) for r in fmt_rows],
        }


# ─── Referral System ──────────────────────────────────────────────────────────

async def add_referral(referrer_id: int, referee_id: int):
    async with db_session() as conn:
        result = await conn.execute('''
            INSERT INTO referrals (referrer_id, referee_id, created_at)
            VALUES ($1, $2, $3)
            ON CONFLICT (referee_id) DO NOTHING
        ''', referrer_id, referee_id, datetime.now())
        if result == "INSERT 0 1":
            await conn.execute(
                'UPDATE users SET referral_count = referral_count + 1 WHERE user_id = $1',
                referrer_id
            )


async def get_referral_count(user_id: int) -> int:
    async with db_session() as conn:
        val = await conn.fetchval(
            'SELECT COUNT(*) FROM referrals WHERE referrer_id = $1', user_id
        )
        return val or 0


# ─── Admin Analytics ──────────────────────────────────────────────────────────

async def get_global_stats():
    async with db_session() as conn:
        stats = {}

        stats["user_count"] = await conn.fetchval('SELECT COUNT(*) FROM users')

        val = await conn.fetchval(
            "SELECT SUM(use_count) FROM stats WHERE emoji_id NOT LIKE 'cache_%'"
        )
        stats["total_uses"] = val or 0

        rows = await conn.fetch(
            "SELECT emoji_id, use_count FROM stats "
            "WHERE emoji_id NOT LIKE 'cache_%' "
            "ORDER BY use_count DESC LIMIT 5"
        )
        stats["top_emojis"] = [(r["emoji_id"], r["use_count"]) for r in rows]

        stats["total_downloads"] = await conn.fetchval('SELECT COUNT(*) FROM downloads')

        row = await conn.fetchrow(
            "SELECT use_count FROM stats WHERE emoji_id = 'cache_hits'"
        )
        stats["cache_hits"] = row["use_count"] if row else 0

        row = await conn.fetchrow(
            "SELECT use_count FROM stats WHERE emoji_id = 'cache_misses'"
        )
        stats["cache_misses"] = row["use_count"] if row else 0

        stats["cached_count"] = await conn.fetchval('SELECT COUNT(*) FROM cached_files')

        return stats


async def get_all_user_ids():
    async with db_session() as conn:
        rows = await conn.fetch('SELECT user_id FROM users')
        return [r["user_id"] for r in rows]
