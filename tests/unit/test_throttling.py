from __future__ import annotations

"""Tests for middleware/throttling.py — rate limiting, exempt commands, Redis failure."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import types


def _make_message(text=None, user_id=100):
    msg = MagicMock(spec=types.Message)
    msg.from_user = MagicMock()
    msg.from_user.id = user_id
    msg.text = text
    return msg


def _make_handler():
    return AsyncMock(return_value="handled")


# ─── Non-message events ───────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_non_message_passes_through():
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware

    mw = ThrottlingMiddleware()
    handler = _make_handler()
    event = MagicMock(spec=types.CallbackQuery)  # not a Message
    result = await mw(handler, event, {})
    handler.assert_called_once_with(event, {})
    assert result == "handled"


@pytest.mark.asyncio
async def test_message_without_from_user_passes_through():
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware

    mw = ThrottlingMiddleware()
    handler = _make_handler()
    msg = MagicMock(spec=types.Message)
    msg.from_user = None
    msg.text = "hello"
    await mw(handler, msg, {})
    handler.assert_called_once()


# ─── Exempt commands ─────────────────────────────────────────────────────────


@pytest.mark.asyncio
@pytest.mark.parametrize("cmd", ["/start", "/lang", "/help", "/settings"])
async def test_exempt_commands_bypass_throttle(cmd):
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware

    mw = ThrottlingMiddleware()
    handler = _make_handler()
    msg = _make_message(text=cmd)
    # Exempt commands should NOT call check_throttle at all
    with patch(
        "tezemoji.infrastructure.resilience.throttling.check_throttle", AsyncMock(return_value=True)
    ) as mock_ct:
        await mw(handler, msg, {})
    handler.assert_called_once()
    mock_ct.assert_not_called()


@pytest.mark.asyncio
async def test_exempt_command_with_bot_mention():
    """'/start@mybot' should also be exempt."""
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware

    mw = ThrottlingMiddleware()
    handler = _make_handler()
    msg = _make_message(text="/start@tezemojibot")
    with patch(
        "tezemoji.infrastructure.resilience.throttling.check_throttle", AsyncMock(return_value=True)
    ) as mock_ct:
        await mw(handler, msg, {})
    handler.assert_called_once()
    mock_ct.assert_not_called()


# ─── Rate limiting ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_first_message_allowed():
    """check_throttle returns True → message passes."""
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware

    mw = ThrottlingMiddleware(rate_limit=1.0)
    handler = _make_handler()
    msg = _make_message(text="hello", user_id=5)
    with patch(
        "tezemoji.infrastructure.resilience.throttling.check_throttle", AsyncMock(return_value=True)
    ):
        await mw(handler, msg, {})
    handler.assert_called_once()


@pytest.mark.asyncio
async def test_throttled_message_dropped():
    """check_throttle returns False → message dropped silently."""
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware

    mw = ThrottlingMiddleware(rate_limit=1.0)
    handler = _make_handler()
    msg = _make_message(text="hello", user_id=5)
    with patch(
        "tezemoji.infrastructure.resilience.throttling.check_throttle",
        AsyncMock(return_value=False),
    ):
        result = await mw(handler, msg, {})
    handler.assert_not_called()
    assert result is None


@pytest.mark.asyncio
async def test_throttle_calls_check_throttle_with_user_id():
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware

    mw = ThrottlingMiddleware(rate_limit=1.0)
    msg = _make_message(text="test", user_id=77)
    with patch(
        "tezemoji.infrastructure.resilience.throttling.check_throttle", AsyncMock(return_value=True)
    ) as mock_ct:
        await mw(_make_handler(), msg, {})
    mock_ct.assert_called_once()
    args = mock_ct.call_args
    assert args[0][0] == 77  # first positional arg is user_id


@pytest.mark.asyncio
async def test_throttle_allowed_calls_handler():
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware

    mw = ThrottlingMiddleware(rate_limit=2.0)
    handler = _make_handler()
    msg = _make_message(text="test", user_id=77)
    with patch(
        "tezemoji.infrastructure.resilience.throttling.check_throttle", AsyncMock(return_value=True)
    ):
        result = await mw(handler, msg, {})
    handler.assert_called_once()
    assert result == "handled"


# ─── Redis failure ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_redis_down_allows_through():
    """If check_throttle raises, middleware must NOT block the message."""
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware

    mw = ThrottlingMiddleware()
    handler = _make_handler()
    msg = _make_message(text="hello")
    with patch(
        "tezemoji.infrastructure.resilience.throttling.check_throttle",
        AsyncMock(side_effect=ConnectionError("Redis down")),
    ):
        await mw(handler, msg, {})
    handler.assert_called_once()
