import sqlite3
import os
from datetime import datetime
import config

DB_PATH = os.path.join(config.DB_DIR, "bot.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Create tables
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            joined_at TIMESTAMP,
            language TEXT DEFAULT 'uz'
        )
    ''')
    
    # Migration: Add language column if it doesn't exist
    try:
        cursor.execute('ALTER TABLE users ADD COLUMN language TEXT DEFAULT "uz"')
    except sqlite3.OperationalError:
        pass # Column already exists
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS stats (
            emoji_id TEXT PRIMARY KEY,
            use_count INTEGER DEFAULT 0
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS file_cache (
            unique_id TEXT PRIMARY KEY,
            file_id TEXT
        )
    ''')
    
    conn.commit()
    conn.close()

def set_user_lang(user_id, lang):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET language = ? WHERE user_id = ?', (lang, user_id))
    conn.commit()
    conn.close()

def get_user_lang(user_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT language FROM users WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()
    conn.close()
    return result[0] if result else config.DEFAULT_LANG

def add_user(user_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('INSERT OR IGNORE INTO users (user_id, joined_at) VALUES (?, ?)', 
                   (user_id, datetime.now()))
    conn.commit()
    conn.close()

def log_emoji_usage(emoji_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO stats (emoji_id, use_count) 
        VALUES (?, 1)
        ON CONFLICT(emoji_id) DO UPDATE SET use_count = use_count + 1
    ''', (emoji_id,))
    conn.commit()
    conn.close()

def get_global_stats():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM users')
    user_count = cursor.fetchone()[0]
    
    cursor.execute('SELECT SUM(use_count) FROM stats')
    total_uses = cursor.fetchone()[0] or 0
    
    cursor.execute('SELECT emoji_id, use_count FROM stats ORDER BY use_count DESC LIMIT 5')
    top_emojis = cursor.fetchall()
    
    conn.close()
    return {
        "user_count": user_count,
        "total_uses": total_uses,
        "top_emojis": top_emojis
    }

def get_all_user_ids():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT user_id FROM users')
    ids = [row[0] for row in cursor.fetchall()]
    conn.close()
    return ids

def save_file_id(unique_id, file_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('INSERT OR REPLACE INTO file_cache (unique_id, file_id) VALUES (?, ?)', (unique_id, file_id))
    conn.commit()
    conn.close()

def get_file_id(unique_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT file_id FROM file_cache WHERE unique_id = ?', (unique_id,))
    result = cursor.fetchone()
    conn.close()
    return result[0] if result else None

# Auto-initialize on import
init_db()
