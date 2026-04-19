import os
import asyncio

# Telegram Bot Token
BOT_TOKEN = "8678767309:AAE_zYZsLXEkBJ6f-jTqaUAbk6JMwHSMShE"

# Admin User IDs (List of IDs)
ADMIN_IDS = [1396503733, 1808327630] # Updated by user

# Branding
BOT_USERNAME = "@TezEmojiBot"

# Redis sozlamalari
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_DB = int(os.getenv("REDIS_DB", 0))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "DaDV98zLUN")
CACHE_TTL = 60 * 60 * 24 * 7  # 7 kun (TTL)

# Global Redis instance (lazy init mentioned in main but can be defined here)
from redis.asyncio import Redis
redis_client = Redis(
    host=REDIS_HOST, 
    port=REDIS_PORT, 
    db=REDIS_DB, 
    password=REDIS_PASSWORD,
    decode_responses=True
)

# Directories
DOWNLOAD_DIR = "downloads"
TEMP_DIR = "temp"
DB_DIR = "db"
LOG_DIR = "logs"

# Limits
MAX_PACK_EMOJIS = 50
CONCURRENT_RENDERS = 5 # How many emojis to process at once
RENDER_TIMEOUT = 30    # Maksimum render vaqti (sekund)
DEFAULT_LANG = "uz"    # Standart til

# Global Semaphore (Initialized in main)
render_semaphore = asyncio.Semaphore(CONCURRENT_RENDERS)

# Bot ishga tushgan vaqt (health check uchun)
import time
BOT_START_TIME = time.time()

# Premium Emojis (Custom Emoji IDs)
PREMIUM_EMOJIS = {
    "WAVE": "6008263495932448198",
    "CHECK": "5348095454527635884",
    "WAIT": "5206356981094310220",
    "BOX": "5409380072291316349",
    "IMAGE": "6030466823290360017",
    "FILM": "5944777041709633960",
    "VIDEO": "5258077307985207053",
    "GIFT": "5778672437122045013",
    "STATS": "5028746137645876535",
    "USER": "6001526766714227911",
    "ROCKET": "5258332798409783582",
    "ERROR": "5852812849780362931",
    "TOP": "5348276504579031076",
    "DOT": "5314509918374480339",
    "PING": "5269563867305879894",
    "UPTIME": "5348236797606379943",
    "PYTHON": "5226717982230591144",
    "RAM": "5373342633798167891",
    "CPU": "5350618807943576963",
    "TEMP": "5298853345241358103",
    "RU": "5449408995691341691",
    "UZ": "5449829434334912605",
    "US": "5202021044105257611",
}

def get_emoji(name, fallback):
    """Returns the HTML for a custom emoji or a fallback standard emoji."""
    if name in PREMIUM_EMOJIS:
        return f'<tg-emoji emoji-id="{PREMIUM_EMOJIS[name]}">{fallback}</tg-emoji>'
    return fallback

# Ensure directories exist
for directory in [DOWNLOAD_DIR, TEMP_DIR, DB_DIR, LOG_DIR]:
    if not os.path.exists(directory):
        os.makedirs(directory)
