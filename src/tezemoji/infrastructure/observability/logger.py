"""Loglash: ``structlog`` hodisalari va standart ``logging`` yozuvlari bitta oqimga tushadi.

Har bir chaqiruv ``logger.info("event_name", key=value)`` ko'rinishida yoziladi. Chiqishlar:
konsol (INFO+), matnli fayl (DEBUG+), JSON fayl (INFO+) va xotiradagi oxirgi xatolar do'koni.
Traceback'larda lokal o'zgaruvchilar qiymati ko'rsatilmaydi — ularda token va parol bo'lishi mumkin.
"""

from __future__ import annotations

import logging
import os
import sys
from collections import deque
from datetime import datetime
from typing import Any

import structlog

from .log_rotation import CompressingRotatingFileHandler
from .logging_setup import redact_processor

__all__ = ["configure_structlog", "get_recent_errors", "setup_logger"]

logger = structlog.get_logger(__name__)

# ─── Xatolar do'koni (oxirgi 50 ta xato xotirada saqlanadi) ──────────────────
_error_store: deque[Any] = deque(maxlen=50)

_DAY = 24 * 60 * 60
_MB = 1024 * 1024
_META_KEYS = {
    "event",
    "level",
    "logger",
    "timestamp",
    "module",
    "func_name",
    "lineno",
    "exc_info",
    "stack_info",
}


def get_recent_errors(count: int = 10) -> list[Any]:
    """Oxirgi N ta xatoni qaytaradi (yangilardan boshlab)."""
    return list(reversed(list(_error_store)))[:count]


def _shared_processors() -> list[Any]:
    return [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.CallsiteParameterAdder(
            [
                structlog.processors.CallsiteParameter.MODULE,
                structlog.processors.CallsiteParameter.FUNC_NAME,
                structlog.processors.CallsiteParameter.LINENO,
            ]
        ),
        structlog.processors.TimeStamper(fmt="%Y-%m-%d %H:%M:%S", utc=False),
        structlog.processors.StackInfoRenderer(),
        redact_processor,
    ]


def configure_structlog() -> None:
    """``structlog`` yozuvlarini standart ``logging`` ga uzatadi."""
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            *_shared_processors(),
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=False,
    )


def _formatter(*processors: Any) -> logging.Formatter:
    return structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=_shared_processors(),
        processors=[structlog.stdlib.ProcessorFormatter.remove_processors_meta, *processors],
    )


def _console_renderer(*, colors: bool) -> Any:
    return structlog.dev.ConsoleRenderer(
        colors=colors, exception_formatter=structlog.dev.plain_traceback
    )


def _message_of(record: logging.LogRecord) -> str:
    """Bitta qatorlik matn: hodisa nomi va uning maydonlari."""
    if not isinstance(record.msg, dict):
        return record.getMessage()
    fields = " ".join(
        f"{key}={value}"
        for key, value in record.msg.items()
        if key not in _META_KEYS and not key.startswith("_")
    )
    return f"{record.msg.get('event', '')} {fields}".strip()


class _ErrorStoreHandler(logging.Handler):
    """Har bir ERROR+ darajadagi log xotiradagi do'konga yoziladi."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            source = record.msg if isinstance(record.msg, dict) else {}
            _error_store.append(
                {
                    "time": datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S"),
                    "level": record.levelname,
                    "message": _message_of(record),
                    "module": source.get("module", record.module),
                    "function": source.get("func_name", record.funcName),
                    "line": source.get("lineno", record.lineno),
                }
            )
        except Exception:  # loglash ilovani to'xtatmasligi kerak
            self.handleError(record)


def setup_logger() -> None:
    """Loglashni sozlaydi. CLI startup jarayonida chaqiriladi; qayta chaqirish takrorlamaydi."""
    configure_structlog()

    # 1. Konsol
    console = logging.StreamHandler(sys.stderr)
    console.setLevel(logging.INFO)
    console.setFormatter(_formatter(_console_renderer(colors=sys.stderr.isatty())))

    logs_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
    os.makedirs(logs_dir, exist_ok=True)
    day = datetime.now().strftime("%Y-%m-%d")

    # 2. Matnli fayl (odam o'qishi uchun)
    text_file = CompressingRotatingFileHandler(
        os.path.join(logs_dir, f"bot_{day}.log"),
        max_bytes=10 * _MB,
        retention_seconds=7 * _DAY,
        compression="zip",
        prune_pattern=r"bot_\d{4}-\d{2}-\d{2}\..*",
    )
    text_file.setLevel(logging.DEBUG)
    text_file.setFormatter(_formatter(_console_renderer(colors=False)))

    # 3. JSON fayl (Grafana Loki / log aggregator uchun), har satrda bitta tekis obyekt
    json_file = CompressingRotatingFileHandler(
        os.path.join(logs_dir, f"bot_json_{day}.log"),
        max_bytes=50 * _MB,
        retention_seconds=30 * _DAY,
        compression="gz",
        prune_pattern=r"bot_json_\d{4}-\d{2}-\d{2}\..*",
    )
    json_file.setLevel(logging.INFO)
    json_file.setFormatter(
        _formatter(
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(ensure_ascii=False, default=str),
        )
    )

    # 4. Xatolarni xotirada saqlash (ERROR+)
    error_store = _ErrorStoreHandler(level=logging.ERROR)

    logging.basicConfig(
        handlers=[console, text_file, json_file, error_store], level=logging.NOTSET, force=True
    )

    for logger_name in ("aiogram.dispatcher", "aiogram.event"):
        logging.getLogger(logger_name).setLevel(logging.INFO)

    logger.info("logging_configured")


configure_structlog()
