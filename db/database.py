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

        await db.commit()
    logger.info("🗄 Ma'lumotlar bazasi asinxron rejimda tayyorlandi ✅")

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
            
        async with db.execute('SELECT SUM(use_count) FROM stats') as c:
            row = await c.fetchone()
            stats["total_uses"] = row[0] if row[0] else 0
            
        async with db.execute('SELECT emoji_id, use_count FROM stats ORDER BY use_count DESC LIMIT 5') as c:
            stats["top_emojis"] = await c.fetchall()
            
        async with db.execute('SELECT COUNT(*) FROM downloads') as c:
            stats["total_downloads"] = (await c.fetchone())[0]

        return stats

async def get_all_user_ids():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute('SELECT user_id FROM users') as cursor:
            rows = await cursor.fetchall()
            return [row[0] for row in rows]
