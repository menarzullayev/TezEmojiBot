from __future__ import annotations
from typing import Dict, List, Optional, Union

import asyncio
import os
import time

from pydantic_settings import BaseSettings, SettingsConfigDict
from redis.asyncio import Redis


class _Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    BOT_TOKEN: str
    ADMIN_IDS: str = ""
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: Optional[str] = None
    POSTGRES_DSN: str = "postgresql://postgres:***REMOVED***@localhost:5433/tezemojibot"
    SERVICE_VERSION: str = "3.0.0"
    DEPLOYMENT_ENVIRONMENT: str = "production"

    # Sentry
    SENTRY_DSN: str = ""
    SENTRY_ENV: str = "production"

    # Vault (optional — if absent, secrets load from .env only)
    VAULT_URL: str = ""
    VAULT_TOKEN: str = ""
    VAULT_ROLE_ID: str = ""
    VAULT_SECRET_ID: str = ""

    # Bot mode: "polling" (local dev) or "webhook" (production with Traefik/Nginx)
    BOT_MODE: str = "polling"
    WEBHOOK_BASE_URL: str = ""
    WEBHOOK_PATH: str = "/webhook"
    WEBHOOK_SECRET: str = ""
    WEBHOOK_PORT: int = 8443

    # Event broker: "memory" | "rabbitmq" | "kafka"
    EVENT_BUS_BACKEND: str = "memory"
    RABBITMQ_URL: str = ""
    KAFKA_BOOTSTRAP: str = ""

    # DB read replica (optional — falls back to primary if empty)
    POSTGRES_READ_DSN: str = ""

    # API Gateway
    API_KEY: str = ""            # X-API-Key required on protected endpoints
    API_GATEWAY_PORT: int = 8080

    # Internal observability endpoints
    INTERNAL_API_HOST: str = "127.0.0.1"
    INTERNAL_API_PORT: int = 9091
    WORKER_METRICS_HOST: str = "127.0.0.1"
    WORKER_METRICS_PORT: int = 9093

    # OpenTelemetry / Jaeger
    OTEL_EXPORTER_OTLP_ENDPOINT: str = "http://127.0.0.1:4317"
    OTEL_EXPORTER_OTLP_INSECURE: bool = True
    OTEL_SERVICE_NAME: str = "tezemojibot"
    OTEL_BOT_SERVICE_NAME: str = "tezemojibot-bot"
    OTEL_WORKER_SERVICE_NAME: str = "tezemojibot-worker"
    OTEL_INTERNAL_SERVICE_NAME: str = "tezemojibot-internal"
    OTEL_RESOURCE_ATTRIBUTES: str = ""
    OTEL_TRACES_SAMPLER: str = "always_on"
    OTEL_TRACES_SAMPLER_ARG: float = 1.0


_s = _Settings()  # type: ignore[call-arg]

# ─── Backwards-compatible module-level exports ───────────────────────────────

BOT_TOKEN: str = _s.BOT_TOKEN
ADMIN_IDS: List[int] = [int(i.strip()) for i in _s.ADMIN_IDS.split(",") if i.strip()]
BOT_USERNAME: str = "@TezEmojiBot"

REDIS_HOST: str = _s.REDIS_HOST
REDIS_PORT: int = _s.REDIS_PORT
REDIS_DB: int = _s.REDIS_DB
REDIS_PASSWORD: Optional[str] = _s.REDIS_PASSWORD
CACHE_TTL: int = 60 * 60 * 24 * 7

POSTGRES_DSN: str = _s.POSTGRES_DSN
SERVICE_VERSION: str = _s.SERVICE_VERSION
DEPLOYMENT_ENVIRONMENT: str = _s.DEPLOYMENT_ENVIRONMENT
SENTRY_DSN: str = _s.SENTRY_DSN
SENTRY_ENV: str = _s.SENTRY_ENV

VAULT_URL: str = _s.VAULT_URL
VAULT_TOKEN: str = _s.VAULT_TOKEN
VAULT_ROLE_ID: str = _s.VAULT_ROLE_ID
VAULT_SECRET_ID: str = _s.VAULT_SECRET_ID

BOT_MODE: str = _s.BOT_MODE
WEBHOOK_BASE_URL: str = _s.WEBHOOK_BASE_URL
WEBHOOK_PATH: str = _s.WEBHOOK_PATH
WEBHOOK_SECRET: str = _s.WEBHOOK_SECRET
WEBHOOK_PORT: int = _s.WEBHOOK_PORT

EVENT_BUS_BACKEND: str = _s.EVENT_BUS_BACKEND
RABBITMQ_URL: str = _s.RABBITMQ_URL
KAFKA_BOOTSTRAP: str = _s.KAFKA_BOOTSTRAP

POSTGRES_READ_DSN: str = _s.POSTGRES_READ_DSN

API_KEY: str = _s.API_KEY
API_GATEWAY_PORT: int = _s.API_GATEWAY_PORT
INTERNAL_API_HOST: str = _s.INTERNAL_API_HOST
INTERNAL_API_PORT: int = _s.INTERNAL_API_PORT
WORKER_METRICS_HOST: str = _s.WORKER_METRICS_HOST
WORKER_METRICS_PORT: int = _s.WORKER_METRICS_PORT
OTEL_EXPORTER_OTLP_ENDPOINT: str = _s.OTEL_EXPORTER_OTLP_ENDPOINT
OTEL_EXPORTER_OTLP_INSECURE: bool = _s.OTEL_EXPORTER_OTLP_INSECURE
OTEL_SERVICE_NAME: str = _s.OTEL_SERVICE_NAME
OTEL_BOT_SERVICE_NAME: str = _s.OTEL_BOT_SERVICE_NAME
OTEL_WORKER_SERVICE_NAME: str = _s.OTEL_WORKER_SERVICE_NAME
OTEL_INTERNAL_SERVICE_NAME: str = _s.OTEL_INTERNAL_SERVICE_NAME
OTEL_RESOURCE_ATTRIBUTES: str = _s.OTEL_RESOURCE_ATTRIBUTES
OTEL_TRACES_SAMPLER: str = _s.OTEL_TRACES_SAMPLER
OTEL_TRACES_SAMPLER_ARG: float = _s.OTEL_TRACES_SAMPLER_ARG

_redis_url = (
    f"redis://:{REDIS_PASSWORD}@{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}"
    if REDIS_PASSWORD
    else f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}"
)
CELERY_BROKER_URL: str = _redis_url
CELERY_RESULT_BACKEND: str = _redis_url

DOWNLOAD_DIR: str = "downloads"
TEMP_DIR: str = "temp"
DB_DIR: str = "db"
LOG_DIR: str = "logs"

MAX_PACK_EMOJIS: int = 50
CONCURRENT_RENDERS: int = 20
RENDER_TIMEOUT: int = 30
DEFAULT_LANG: str = "uz"

_redis_client_instance = Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    db=REDIS_DB,
    password=REDIS_PASSWORD,
    decode_responses=True,
    socket_timeout=1.0,
    socket_connect_timeout=1.0,
)


class RedisProxy:
    """
    Proxy for Redis client that enables seamless switching between global and task-local scope.

    In Celery workers, it uses a task-local Redis client managed by the worker runtime
    (bound to the current event loop). In Bot or API processes, it falls back to the
    shared global client instance. This prevents 'Event loop is closed' errors.
    """
    def __init__(self, global_client: Redis):
        self._global = global_client

    def _get_client(self) -> Redis:
        """
        Dynamically resolve the appropriate Redis client based on execution context.
        """
        try:
            # We use a deferred import to avoid top-level circular dependency with worker_runtime
            from tezemoji.runtime.worker_runtime import get_current_worker_redis
            return get_current_worker_redis() or self._global
        except (ImportError, RuntimeError, AttributeError):
            # Fallback to global client if runtime helper is unavailable or context is missing
            return self._global

    def __getattr__(self, name):
        return getattr(self._get_client(), name)


redis_client = RedisProxy(_redis_client_instance)

render_semaphore = asyncio.Semaphore(CONCURRENT_RENDERS)

BOT_START_TIME: float = time.time()

# Unicode char → Premium emoji ID.
# Used by texts.apply_premium_emojis() to auto-replace standard Unicode at render time.
# Add new entries here; texts.py will pick them up automatically — no other changes needed.
EMOJI_TO_ID: Dict[str, str] = {
    # ── Locale-verified (29) ─────────────────────────────────────────────────
    "⏳": "5206356981094310220",
    "⚠️": "5377620300965888937",
    "✅": "5348135243104664976",
    "❌": "5852812849780362931",
    "❓": "5217923139043859867",
    "⚙️": "5348412779596365405",
    "⭐": "5229227046290343318",
    "🆓": "5220112408428689309",
    "🇬🇧": "5202021044105257611",
    "🇷🇺": "5449408995691341691",
    "🇹🇷": "5226948110873278599",
    "🇺🇸": "5202021044105257611",
    "🇺🇿": "5449829434334912605",
    "🎉": "5219811335516208868",
    "🎞": "5944777041709633960",
    "🎬": "5375464961822695044",
    "🎯": "5310278924616356636",
    "👋": "6008263495932448198",
    "👇": "5172653165836763657",
    "👥": "6001526766714227911",
    "💎": "5343636681473935403",
    "💾": "5373342633798167891",
    "📅": "5274055917766202507",
    "📊": "5296265790654264117",
    "📖": "5226512880362332956",
    "📥": "4927168846835483197",
    "📦": "5778672437122045013",
    "📹": "5258077307985207053",
    "🔖": "4929214028657460019",
    "🔧": "5341715473882955310",
    "🖼": "6030466823290360017",
    "🛑": "5463131536461144809",
    # ── Admin-panel only (9) ─────────────────────────────────────────────────
    "👤": "6001526766714227911",
    "🚀": "5258332798409783582",
    "🔝": "5348276504579031076",
    "🔹": "5314509918374480339",
    "🏓": "5269563867305879894",
    "⏱": "5348236797606379943",
    "🐍": "5226717982230591144",
    "⚡": "5350618807943576963",
    "📂": "5298853345241358103",
    # ── Format Icons (contextual) ────────────────────────────────────────────
    "FMT_PNG":   "6030466823290360017",  # 🖼
    "FMT_WEBP":  "6030466823290360017",  # 🖼
    "FMT_APNG":  "6030466823290360017",  # 🖼
    "FMT_TGS":   "5944777041709633960",  # 🎞
    "FMT_ZIP":   "5778672437122045013",  # 📦
    "FMT_GIF":   "5944777041709633960",  # 🎞
    "FMT_MP4":   "5258077307985207053",  # 📹
    "FMT_EMOJI": "5310278924616356636",  # 🎯
}


for _dir in [DOWNLOAD_DIR, TEMP_DIR, DB_DIR, LOG_DIR]:
    os.makedirs(_dir, exist_ok=True)
