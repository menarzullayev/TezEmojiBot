from __future__ import annotations

from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message

from tezemoji.domain.exceptions import DomainError
from tezemoji.presentation.bot.middleware.error_middleware import (
    ErrorMiddleware,
    _get_lang_safe,
    _get_user_id,
    _reply,
)


class MockDomainError(DomainError):
    i18n_key = "custom_error"


@pytest.mark.asyncio
async def test_error_middleware_success():
    mw = ErrorMiddleware()
    handler = AsyncMock(return_value="ok")
    res = await mw(handler, MagicMock(), {})
    assert res == "ok"


@pytest.mark.asyncio
async def test_error_middleware_domain_error():
    mw = ErrorMiddleware()
    handler = AsyncMock(side_effect=MockDomainError("boom"))
    event = MagicMock()
    event.from_user.id = 123

    with (
        patch(
            "tezemoji.presentation.bot.middleware.error_middleware._get_lang_safe",
            AsyncMock(return_value="en"),
        ),
        patch(
            "tezemoji.presentation.bot.middleware.error_middleware.get_text",
            return_value="Translated Error",
        ),
        patch(
            "tezemoji.presentation.bot.middleware.error_middleware._reply", AsyncMock()
        ) as mock_reply,
    ):
        await mw(handler, event, {})
        mock_reply.assert_awaited_with(event, "Translated Error")


@pytest.mark.asyncio
async def test_error_middleware_unhandled_error():
    mw = ErrorMiddleware()
    handler = AsyncMock(side_effect=ValueError("internal"))
    event = MagicMock(spec=Message)
    user = MagicMock()
    user.id = 123
    event.from_user = user

    with (
        patch(
            "tezemoji.presentation.bot.middleware.error_middleware._get_lang_safe",
            AsyncMock(return_value="uz"),
        ),
        patch("tezemoji.modules.shared.texts.get_text", return_value="Generic Error"),
    ):
        await mw(handler, event, {})
        # Should contain tech info
        args, kwargs = event.answer.call_args
        assert "ValueError" in args[0]
        assert "internal" in args[0]


@pytest.mark.asyncio
async def test_error_middleware_telegram_error():
    mw = ErrorMiddleware()
    # Mocking TelegramAPIError is tricky, use a subclass
    bad = TelegramBadRequest(method=cast(Any, "test"), message="bad stuff")
    handler = AsyncMock(side_effect=bad)
    event = MagicMock(spec=Message)
    user = MagicMock()
    user.id = 123
    event.from_user = user

    with (
        patch(
            "tezemoji.presentation.bot.middleware.error_middleware._get_lang_safe",
            AsyncMock(return_value="uz"),
        ),
        patch("tezemoji.modules.shared.texts.get_text", return_value="Generic Error"),
    ):
        await mw(handler, event, {})
        args, kwargs = event.answer.call_args
        assert "test: bad stuff" in args[0]


def test_get_user_id():
    m = MagicMock(spec=Message)
    m.from_user = MagicMock()
    m.from_user.id = 1
    assert _get_user_id(m) == 1

    c = MagicMock(spec=CallbackQuery)
    c.from_user = MagicMock()
    c.from_user.id = 2
    assert _get_user_id(c) == 2

    assert _get_user_id(object()) is None


@pytest.mark.asyncio
async def test_get_lang_safe():
    assert await _get_lang_safe(None) == "uz"
    with patch(
        "tezemoji.modules.users.infrastructure.user_repository.get_user_lang",
        AsyncMock(return_value="tr"),
    ):
        assert await _get_lang_safe(123) == "tr"

    with patch(
        "tezemoji.modules.users.infrastructure.user_repository.get_user_lang",
        AsyncMock(side_effect=Exception),
    ):
        assert await _get_lang_safe(123) == "uz"


@pytest.mark.asyncio
async def test_reply_exception_safety():
    # Should not raise even if event.answer raises
    event = MagicMock(spec=Message)
    event.answer.side_effect = Exception("dead")
    await _reply(event, "hi")  # No raise
