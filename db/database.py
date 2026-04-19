import aiosqlite
import os
from datetime import datetime
import config
from loguru import logger

DB_PATH = os.path.join(config.DB_DIR, "bot.db")

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        # 1. Users table expansion
        await db.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                joined_at TIMESTAMP,
                language TEXT DEFAULT 'uz',
                username TEXT,
                first_name TEXT,
                last_active TIMESTAMP,
                total_downloads INTEGER DEFAULT 0
            )
        ''')
        
        # Migration for existing users table
        columns = [row[1] for row in await (await db.execute("PRAGMA table_info(users)")).fetchall()]
        if "username" not in columns:
            await db.execute('ALTER TABLE users ADD COLUMN username TEXT')
        if "first_name" not in columns:
            await db.execute('ALTER TABLE users ADD COLUMN first_name TEXT')
        if "last_active" not in columns:
            await db.execute('ALTER TABLE users ADD COLUMN last_active TIMESTAMP')
        if "total_downloads" not in columns:
            await db.execute('ALTER TABLE users ADD COLUMN total_downloads INTEGER DEFAULT 0')

        # 2. Stats table (Legacy emoji usage)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS stats (
                emoji_id TEXT PRIMARY KEY,
                use_count INTEGER DEFAULT 0
            )
        ''')

        # 3. File cache (From Phase 2)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS file_cache (
                unique_id TEXT PRIMARY KEY,
                file_id TEXT
            )
        ''')

        # 4. Emoji Cache [NEW]
        await db.execute('''
            CREATE TABLE IF NOT EXISTS emoji_cache (
                emoji_id TEXT PRIMARY KEY,
                set_name TEXT,
                file_type TEXT,
                cached_at TIMESTAMP
            )
        ''')

        # 5. Downloads History [NEW]
        await db.execute('''
            CREATE TABLE IF NOT EXISTS downloads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                emoji_id TEXT,
                format TEXT,
                file_size INTEGER,
                created_at TIMESTAMP
            )
        ''')

        # 6. Cached Files [NEW]
        await db.execute('''
            CREATE TABLE IF NOT EXISTS cached_files (
                emoji_id TEXT,
                format TEXT,
                file_id TEXT,
                created_at TIMESTAMP,
                PRIMARY KEY (emoji_id, format)
            )
        ''')

        await db.commit()
    logger.info("🗄 Ma'lumotlar bazasi asinxron rejimda tayyorlandi ✅")

# ─── Caching Logic (Redis + SQLite) ──────────────────────────────────────────

async def get_cached_file(emoji_id, format_name):
    """Checks Redis first, then SQLite for a cached file_id."""
    redis_key = f"cache:{emoji_id}:{format_name}"
    
    # 1. Try Redis
    try:
        cached_id = await config.redis_client.get(redis_key)
        if cached_id:
            logger.debug("⚡ Redis Cache Hit: {}:{}", emoji_id, format_name)
            await log_cache_stat("hits")
            return cached_id
    except Exception as e:
        logger.error("Redis error: {}", e)

    # 2. Try SQLite
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            'SELECT file_id FROM cached_files WHERE emoji_id = ? AND format = ?', 
            (emoji_id, format_name)
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                file_id = row[0]
                logger.debug("📂 SQLite Cache Hit: {}:{}", emoji_id, format_name)
                # Restore to Redis for next time
                try:
                    await config.redis_client.setex(redis_key, config.CACHE_TTL, file_id)
                except Exception: pass
                
                await log_cache_stat("hits")
                return file_id

    await log_cache_stat("misses")
    return None

async def save_to_cache(emoji_id, format_name, file_id):
    """Saves file_id to both SQLite and Redis."""
    redis_key = f"cache:{emoji_id}:{format_name}"
    
    # 1. Save to SQLite
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            INSERT OR REPLACE INTO cached_files (emoji_id, format, file_id, created_at)
            VALUES (?, ?, ?, ?)
        ''', (emoji_id, format_name, file_id, datetime.now()))
        await db.commit()
    
    # 2. Save to Redis
    try:
        await config.redis_client.setex(redis_key, config.CACHE_TTL, file_id)
    except Exception as e:
        logger.error("Redis save error: {}", e)
    
    logger.debug("💾 Cached: {}:{}", emoji_id, format_name)

async def log_cache_stat(stat_type):
    """Logs cache hits or misses."""
    key = f"cache_{stat_type}"
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            INSERT INTO stats (emoji_id, use_count) 
            VALUES (?, 1)
            ON CONFLICT(emoji_id) DO UPDATE SET use_count = use_count + 1
        ''', (key,))
        await db.commit()

async def clear_cache():
    """Clears both Redis and SQLite cache."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('DELETE FROM cached_files')
        await db.commit()
    try:
        keys = await config.redis_client.keys("cache:*")
        if keys:
            await config.redis_client.delete(*keys)
    except Exception: pass
    logger.warning("🧹 Kesh toliq tozalandi!")

async def delete_from_cache(emoji_id, format_name):
    """Deletes a specific invalid entry from SQLite and Redis."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('DELETE FROM cached_files WHERE emoji_id = ? AND format = ?', (emoji_id, format_name))
        await db.commit()
    try:
        redis_key = f"cache:{emoji_id}:{format_name}"
        await config.redis_client.delete(redis_key)
    except Exception: pass
    logger.info("🗑 Keshdan o'chirildi (invalid file_id): {}:{}", emoji_id, format_name)

# ─── User Functions ─────────────────────────────────────────────────────────

async def add_user(user_id, username=None, first_name=None):
    async with aiosqlite.connect(DB_PATH) as db:
        now = datetime.now()
        await db.execute('''
            INSERT INTO users (user_id, joined_at, username, first_name, last_active) 
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET 
                username = excluded.username,
                first_name = excluded.first_name,
                last_active = excluded.last_active
        ''', (user_id, now, username, first_name, now))
        await db.commit()

async def get_user_lang(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute('SELECT language FROM users WHERE user_id = ?', (user_id,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else config.DEFAULT_LANG

async def set_user_lang(user_id, lang):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('UPDATE users SET language = ? WHERE user_id = ?', (lang, user_id))
        await db.commit()

# ─── Emoji & File Stats ─────────────────────────────────────────────────────

async def log_emoji_usage(emoji_id):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            INSERT INTO stats (emoji_id, use_count) 
            VALUES (?, 1)
            ON CONFLICT(emoji_id) DO UPDATE SET use_count = use_count + 1
        ''', (emoji_id,))
        await db.commit()

async def save_file_id(unique_id, file_id):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('INSERT OR REPLACE INTO file_cache (unique_id, file_id) VALUES (?, ?)', (unique_id, file_id))
        await db.commit()

async def get_file_id(unique_id):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute('SELECT file_id FROM file_cache WHERE unique_id = ?', (unique_id,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else None

# ─── Download Logging ───────────────────────────────────────────────────────

async def log_download(user_id, emoji_id, format_name, file_size):
    async with aiosqlite.connect(DB_PATH) as db:
        # Log to downloads table
        await db.execute('''
            INSERT INTO downloads (user_id, emoji_id, format, file_size, created_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, emoji_id, format_name, file_size, datetime.now()))
        
        # Update user total_downloads
        await db.execute('UPDATE users SET total_downloads = total_downloads + 1 WHERE user_id = ?', (user_id,))
        await db.commit()

# ─── Admin Analytics ────────────────────────────────────────────────────────

async def get_global_stats():
    async with aiosqlite.connect(DB_PATH) as db:
        stats = {}
        async with db.execute('SELECT COUNT(*) FROM users') as c:
            stats["user_count"] = (await c.fetchone())[0]
            
        async with db.execute('SELECT SUM(use_count) FROM stats WHERE emoji_id NOT LIKE "cache_%"') as c:
            row = await c.fetchone()
            stats["total_uses"] = row[0] if row[0] else 0
            
        async with db.execute('SELECT emoji_id, use_count FROM stats WHERE emoji_id NOT LIKE "cache_%" ORDER BY use_count DESC LIMIT 5') as c:
            stats["top_emojis"] = await c.fetchall()
            
        async with db.execute('SELECT COUNT(*) FROM downloads') as c:
            stats["total_downloads"] = (await c.fetchone())[0]

        # Cache stats
        async with db.execute('SELECT use_count FROM stats WHERE emoji_id = "cache_hits"') as c:
            row = await c.fetchone()
            stats["cache_hits"] = row[0] if row else 0
            
        async with db.execute('SELECT use_count FROM stats WHERE emoji_id = "cache_misses"') as c:
            row = await c.fetchone()
            stats["cache_misses"] = row[0] if row else 0

        async with db.execute('SELECT COUNT(*) FROM cached_files') as c:
            stats["cached_count"] = (await c.fetchone())[0]

        return stats

async def get_all_user_ids():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute('SELECT user_id FROM users') as cursor:
            rows = await cursor.fetchall()
            return [row[0] for row in rows]
