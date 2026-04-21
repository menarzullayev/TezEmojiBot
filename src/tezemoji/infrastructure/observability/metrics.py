import time

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

from tezemoji.config import settings as config
from tezemoji.infrastructure.db.core import get_pool

# Alohida registry — Celery worker'lari bilan to'qnashmaslik uchun
registry = CollectorRegistry()

bot_updates_total = Counter(
    "tezemojibot_updates_total",
    "Bot tomonidan qabul qilingan update'lar soni",
    ["type"],
    registry=registry,
)

tasks_total = Counter(
    "tezemojibot_tasks_total",
    "Celery task'lari soni",
    ["task_type", "status"],
    registry=registry,
)

task_duration_seconds = Histogram(
    "tezemojibot_task_duration_seconds",
    "Celery task bajarilish vaqti (sekund)",
    ["task_type"],
    buckets=[5, 15, 30, 60, 90, 120, 150],
    registry=registry,
)

cache_ops_total = Counter(
    "tezemojibot_cache_ops_total",
    "Kesh operatsiyalari soni",
    ["layer", "result"],
    registry=registry,
)

users_total = Gauge(
    "tezemojibot_users_total",
    "Bazadagi jami foydalanuvchilar soni",
    registry=registry,
)

uptime_seconds = Gauge(
    "tezemojibot_uptime_seconds",
    "Bot ishga tushganidan beri o'tgan vaqt (sekund)",
    registry=registry,
)


def get_metrics_response() -> tuple[bytes, str]:
    """aiohttp response uchun (body, content_type) qaytaradi."""
    uptime_seconds.set(time.time() - config.BOT_START_TIME)
    return generate_latest(registry), CONTENT_TYPE_LATEST


async def refresh_user_count():
    """DB dan user sonini yangilaydi — periodic yoki request'da chaqiriladi."""
    try:
        pool = get_pool()
        if pool:
            val = await pool.fetchval("SELECT COUNT(*) FROM users")
            users_total.set(val or 0)
    except Exception:
        pass
