from __future__ import annotations

from typing import Optional

import sentry_sdk
import structlog

from tezemoji.config import settings as config

logger = structlog.get_logger(__name__)


def init_sentry() -> None:
    """Initialize Sentry SDK for error tracking."""
    if not config.SENTRY_DSN:
        logger.warning("sentry_disabled_no_dsn")
        return

    sentry_sdk.init(
        dsn=config.SENTRY_DSN,
        environment=config.SENTRY_ENV,
        release=f"tezemojibot@{config.SERVICE_VERSION}",
        traces_sample_rate=0.1,
        # sentry-sdk 3: profile the sampled traces (replaces profiles_sample_rate)
        profile_session_sample_rate=0.1,
        profile_lifecycle="trace",
    )
    logger.info("sentry_initialized", sentry_env=config.SENTRY_ENV)

def set_user_context(user_id: int, username: Optional[str] = None) -> None:
    """Set user context for the current Sentry scope."""
    sentry_sdk.set_user({
        "id": str(user_id),
        "username": username,
    })
