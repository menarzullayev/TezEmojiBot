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
            joined_at TIMESTAMP
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS stats (
            emoji_id TEXT PRIMARY KEY,
            use_count INTEGER DEFAULT 0
        )
    ''')
    
    conn.commit()
    conn.close()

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

# Auto-initialize on import
init_db()
