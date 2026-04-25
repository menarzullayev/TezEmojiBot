from __future__ import annotations
from typing import Optional, Union

import logging
import os
import sys
from collections import deque

from loguru import logger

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


class InterceptHandler(logging.Handler):
    """
    Standard logging dan kelayotgan barcha xabarlarni loguru ga yo'naltiruvchi handler.
    Bu aiogram va boshqa kutubxonalarning xatolarini ushlab qolish uchun kerak.
    """
    def emit(self, record):
        # Loguru darajasini aniqlash
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        # Xabarni loguru ga yuborish
        frame, depth = logging.currentframe(), 2
        while frame.f_code.co_filename == logging.__file__:
            next_frame = frame.f_back
            if next_frame is None:
                break
            frame = next_frame
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).log(level, record.getMessage())


def setup_logger():
    """Loguru ni sozlash. CLI startup jarayonida chaqiriladi."""
    # Standart loguru handlerini o'chirish
    logger.remove()

    # 1. Konsol uchun handler
    logger.add(
        sys.stderr,
        level="INFO",
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{module}</cyan>:<cyan>{function}</cyan> — <level>{message}</level>",
        colorize=True,
    )

    # 2. Fayl uchun handler (human-readable)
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

    # 3. JSON structured log (Grafana Loki / log aggregator uchun)
    logger.add(
        os.path.join(logs_dir, "bot_json_{time:YYYY-MM-DD}.log"),
        level="INFO",
        serialize=True,          # loguru built-in JSON format
        rotation="50 MB",
        retention="30 days",
        compression="gz",
        encoding="utf-8",
    )

    # 4. Xatolarni xotirada saqlash (ERROR+)
    logger.add(
        _error_sink,
        level="ERROR",
    )

    # 4. Standart logging ni loguru ga yo'naltirish
    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)
    
    # Aiogram loggerlarini sozlash (ixtiyoriy, lekin foydali)
    for logger_name in ("aiogram.dispatcher", "aiogram.event"):
        logging.getLogger(logger_name).setLevel(logging.INFO)

    logger.info("Universal Logger tizimi ishga tushdi ✅ (Aiogram xatolari ham endi logda)")
