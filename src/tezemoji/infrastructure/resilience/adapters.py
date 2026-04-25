from __future__ import annotations
from typing import Optional, Union

"""Resilience wrappers for external services."""

from aiohttp import ClientError

from .circuit_breaker import with_circuit_breaker
from .exceptions import TransientError

# ── Telegram API calls ─────────────────────────────────────────────────────

def handle_telegram_error(exc: Exception) -> Optional[TransientError]:
    """Classify Telegram errors — transient or fatal."""
    # Network errors → retry
    if isinstance(exc, (ConnectionError, TimeoutError)):
        return TransientError(f"Telegram network error: {exc}")
    # ClientError (status >= 500, etc) → retry
    if isinstance(exc, ClientError):
        return TransientError(f"Telegram client error: {exc}")
    # API too many requests → retry
    if "too_many_requests" in str(exc).lower():
        return TransientError(f"Telegram rate limit: {exc}")
    return None


# Decorator for bot.send_message, bot.send_photo, etc.
telegram_breaker = lambda func: with_circuit_breaker(
    name="telegram_api",
    failure_threshold=5,
    recovery_timeout=60.0,
    retries=3,
    backoff_factor=2.0,
)(func)


# ── Database operations ────────────────────────────────────────────────────

def handle_db_error(exc: Exception) -> Optional[TransientError]:
    """Classify DB errors — transient (retry) or fatal (fail)."""
    # Connection pool exhausted → retry
    if "no more connections available" in str(exc).lower():
        return TransientError(f"DB connection pool: {exc}")
    # Deadlock → retry
    if "deadlock" in str(exc).lower():
        return TransientError(f"DB deadlock: {exc}")
    # Timeout → retry
    if "timeout" in str(exc).lower():
        return TransientError(f"DB timeout: {exc}")
    # Connection reset → retry
    if "connection reset" in str(exc).lower():
        return TransientError(f"DB connection reset: {exc}")
    return None


db_breaker = lambda func: with_circuit_breaker(
    name="database",
    failure_threshold=7,
    recovery_timeout=30.0,
    retries=2,
    backoff_factor=1.5,
)(func)


# ── Conversion tasks (Celery) ──────────────────────────────────────────────

conversion_breaker = lambda func: with_circuit_breaker(
    name="conversion_service",
    failure_threshold=3,
    recovery_timeout=120.0,
    retries=2,
    backoff_factor=3.0,
)(func)
