"""
Markazlashtirilgan logging tizimi (loguru).
Barcha modullar shu yerdan log oladi.
"""
import sys
import os
from datetime import datetime
from collections import deque
from loguru import logger
import config

# ─── Xatolar do'koni (oxirgi 50 ta xato xotirada saqlanadi) ──────────────────
_error_store: deque = deque(maxlen=50)


def get_recent_errors(count: int = 10) -> list:
    """Oxirgi N ta xatoni qaytaradi (yangilardan boshlab)."""
    return list(reversed(list(_error_store)))[:count]


def _error_sink(message):
    """Har bir ERROR+ darajadagi log xotiradagi do'konga yoziladi."""
    record = message.record
    _error_store.append({
        "time": record["time"].strftime("%Y-%m-%d %H:%M:%S"),
        "level": record["level"].name,
        "message": record["message"],
        "module": record["module"],
        "function": record["function"],
        "line": record["line"],
    })


def setup_logger():
    """Loguru ni sozlash. main.py da chaqiriladi."""
    # Standart handler ni o'chirish
    logger.remove()

    # ── 1. Konsolga chiqarish (INFO+) ────────────────────────────────────────
    logger.add(
        sys.stderr,
        level="INFO",
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{module}</cyan>:<cyan>{function}</cyan> — <level>{message}</level>",
        colorize=True,
    )

    # ── 2. Faylga yozish (DEBUG+, 10 MB aylantirish) ─────────────────────────
    logs_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
    os.makedirs(logs_dir, exist_ok=True)

    logger.add(
        os.path.join(logs_dir, "bot_{time:YYYY-MM-DD}.log"),
        level="DEBUG",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {module}:{function}:{line} — {message}",
        rotation="10 MB",
        retention="7 days",
        compression="zip",
        encoding="utf-8",
    )

    # ── 3. Xatolarni xotiraga yozish (ERROR+) ────────────────────────────────
    logger.add(
        _error_sink,
        level="ERROR",
        format="{message}",
    )

    logger.info("Logger tizimi ishga tushdi ✅")
