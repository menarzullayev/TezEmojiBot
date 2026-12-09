from __future__ import annotations

import logging
import re
from typing import Any

import sentry_sdk
import structlog
from sentry_sdk import Transport
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.types import Event, Hint

from tezemoji.config import settings as config

logger = structlog.get_logger(__name__)

# Bot tokens appear in Bot API URLs, which network errors quote.
_TOKEN = re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}")


def _redact(value: Any) -> Any:
    if isinstance(value, str):
        return _TOKEN.sub("[token]", value)
    if isinstance(value, dict):
        return {key: _redact(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def _scrub(event: Event, hint: Hint) -> Event:
    # Log arguments carry user and chat ids: keep only the message template.
    entry = event.get("logentry")
    if entry:
        record = hint.get("log_record")
        if record is not None and isinstance(record.msg, dict):
            message = str(record.msg.get("event", ""))
        else:
            message = str(entry.get("message", ""))
        event["logentry"] = {"message": message}
    event.pop("extra", None)
    cleaned: Event = _redact(event)
    return cleaned


def init_sentry(*, transport: Transport | None = None) -> None:
    """Initialize Sentry: logged errors only, no locals, user data, breadcrumbs or request data."""
    if not config.SENTRY_DSN:
        logger.warning("sentry_disabled_no_dsn")
        return

    sentry_sdk.init(
        dsn=config.SENTRY_DSN,
        environment=config.SENTRY_ENV,
        release=f"tezemojibot@{config.SERVICE_VERSION}",
        transport=transport,
        before_send=_scrub,
        data_collection={
            "user_info": False,
            "stack_frame_variables": False,
            "http_bodies": [],
            "cookies": {"mode": "off"},
            "url_query_params": {"mode": "off"},
            "database_query_data": False,
            "queues": False,
        },
        max_breadcrumbs=0,
        auto_enabling_integrations=False,
        # Handlers catch and log their errors: this is what sends them (level=None: no breadcrumbs).
        integrations=[LoggingIntegration(level=None, event_level=logging.ERROR)],
        # Traces and profiles are off: span data can carry user ids or message text.
        traces_sample_rate=0.0,
    )
    logger.info("sentry_initialized", sentry_env=config.SENTRY_ENV)
