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
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.set = AsyncMock(return_value=None)
        await mw(handler, msg, {})
    handler.assert_called_once()
    mock_redis.set.assert_not_called()


@pytest.mark.asyncio
async def test_exempt_command_with_bot_mention():
    """'/start@mybot' should also be exempt."""
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware
    mw = ThrottlingMiddleware()
    handler = _make_handler()
    msg = _make_message(text="/start@tezemojibot")
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.set = AsyncMock(return_value=None)
        await mw(handler, msg, {})
    handler.assert_called_once()
    mock_redis.set.assert_not_called()


# ─── Rate limiting ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_first_message_allowed():
    """Redis SET nx=True returns truthy → first message passes."""
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware
    mw = ThrottlingMiddleware(rate_limit=1.0)
    handler = _make_handler()
    msg = _make_message(text="hello", user_id=5)
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.set = AsyncMock(return_value=True)  # SET succeeded
        await mw(handler, msg, {})
    handler.assert_called_once()


@pytest.mark.asyncio
async def test_throttled_message_dropped():
    """Redis SET nx=True returns None/falsy → message dropped silently."""
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware
    mw = ThrottlingMiddleware(rate_limit=1.0)
    handler = _make_handler()
    msg = _make_message(text="hello", user_id=5)
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.set = AsyncMock(return_value=None)  # already set
        result = await mw(handler, msg, {})
    handler.assert_not_called()
    assert result is None


@pytest.mark.asyncio
async def test_throttle_key_format():
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware
    mw = ThrottlingMiddleware(rate_limit=1.0)
    msg = _make_message(text="test", user_id=77)
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.set = AsyncMock(return_value=True)
        await mw(_make_handler(), msg, {})
    call_args = mock_redis.set.call_args
    assert call_args[0][0] == "throttle:77"


@pytest.mark.asyncio
async def test_throttle_key_uses_rate_limit_ttl():
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware
    mw = ThrottlingMiddleware(rate_limit=2.0)
    msg = _make_message(text="test", user_id=77)
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.set = AsyncMock(return_value=True)
        await mw(_make_handler(), msg, {})
    call_kwargs = mock_redis.set.call_args[1]
    assert call_kwargs.get("ex") == 2  # max(1, int(2.0))


# ─── Redis failure ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_redis_down_allows_through():
    """If Redis raises, middleware must NOT block the message."""
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware
    mw = ThrottlingMiddleware()
    handler = _make_handler()
    msg = _make_message(text="hello")
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.set = AsyncMock(side_effect=ConnectionError("Redis down"))
        await mw(handler, msg, {})
    handler.assert_called_once()
