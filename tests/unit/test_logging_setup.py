from __future__ import annotations

import io
import json
import logging
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
import structlog
from aiogram.types import Update

from tezemoji.infrastructure.observability.context_aiogram import UpdateLogContext
from tezemoji.infrastructure.observability.logging_setup import MASK, configure_logging


@pytest.fixture(autouse=True)
def _restore_logging() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)
    structlog.reset_defaults()


def _json_lines(stream: io.StringIO) -> list[dict[str, Any]]:
    return [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]


def test_configure_logging_writes_json_and_masks_secret_keys() -> None:
    stream = io.StringIO()
    configure_logging("INFO", log_format="json", stream=stream)

    structlog.get_logger("test").info("order_created", user_id=1, api_key="abc", note="ok")

    (line,) = _json_lines(stream)
    assert line["event"] == "order_created"
    assert line["user_id"] == 1
    assert line["api_key"] == MASK
    assert line["note"] == "ok"


def test_bot_token_shaped_value_is_masked_anywhere() -> None:
    stream = io.StringIO()
    configure_logging("INFO", log_format="json", stream=stream)
    token = "123456789:" + "A" * 35

    structlog.get_logger("test").info("send_failed", detail=f"token={token}")

    assert token not in stream.getvalue()
    assert MASK in stream.getvalue()


async def test_update_context_binds_update_user_and_chat_ids() -> None:
    seen: dict[str, Any] = {}

    async def handler(event: Any, data: dict[str, Any]) -> None:
        seen.update(structlog.contextvars.get_contextvars())

    event = MagicMock(spec=Update)
    event.update_id = 7
    event.event_type = "message"
    await UpdateLogContext()(
        handler,
        event,
        {"event_from_user": SimpleNamespace(id=42), "event_chat": SimpleNamespace(id=9)},
    )

    assert seen["update_id"] == 7
    assert seen["user_id"] == 42
    assert seen["chat_id"] == 9
