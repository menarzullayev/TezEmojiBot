from __future__ import annotations

import time
from typing import Tuple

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

user_onboarding_total = Counter(
    "tezemojibot_user_onboarding_total",
    "Foydalanuvchi onboarding bosqichlari",
    ["step", "lang"],
    registry=registry,
)

ab_variant_shown = Counter(
    "tezemojibot_ab_variant_shown_total",
    "A/B test variant ko'rsatilganligi",
    ["experiment", "variant", "lang"],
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

handler_duration_seconds = Histogram(
    "tezemojibot_handler_duration_seconds",
    "Handler bajarilish vaqti (sekund)",
    ["handler", "status"],
    buckets=[0.1, 0.5, 1, 2, 5, 10],
    registry=registry,
)

db_query_duration_seconds = Histogram(
    "tezemojibot_db_query_duration_seconds",
    "DB so'rovi vaqti (sekund)",
    ["operation"],
    buckets=[0.01, 0.05, 0.1, 0.5, 1, 5],
    registry=registry,
)

handler_errors_total = Counter(
    "tezemojibot_handler_errors_total",
    "Handler xatolar soni",
    ["handler", "error_type"],
    registry=registry,
)

circuit_breaker_state = Gauge(
    "tezemojibot_circuit_breaker_state",
    "Circuit breaker holati (0=closed, 1=half_open, 2=open)",
    ["service"],
    registry=registry,
)

retries_total = Counter(
    "tezemojibot_retries_total",
    "Retry qo'ng'iroqlari soni",
    ["operation", "status"],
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

component_status = Gauge(
    "tezemojibot_component_status",
    "Runtime component holati (1=healthy, 0=unhealthy)",
    ["component"],
    registry=registry,
)

readiness_status = Gauge(
    "tezemojibot_readiness_status",
    "Service readiness holati (1=ready, 0=not ready)",
    registry=registry,
)

release_info = Gauge(
    "tezemojibot_release_info",
    "Release metadata gauge",
    ["version"],
    registry=registry,
)


def get_metrics_response() -> Tuple[bytes, str]:
    """aiohttp response uchun (body, content_type) qaytaradi."""
    uptime_seconds.set(time.time() - config.BOT_START_TIME)
    release_info.labels(version=config.SERVICE_VERSION).set(1)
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


def update_component_health(*, db_ok: bool, redis_ok: bool) -> None:
    component_status.labels(component="db").set(int(db_ok))
    component_status.labels(component="redis").set(int(redis_ok))
    readiness_status.set(int(db_ok and redis_ok))
