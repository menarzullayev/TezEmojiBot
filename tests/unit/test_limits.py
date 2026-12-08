from __future__ import annotations

"""Tests for utils/limits.py — daily counter, premium check, keyboard."""
from unittest.mock import AsyncMock, patch

import pytest

# ─── get_daily_usage ─────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_daily_usage_redis_hit():
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.get = AsyncMock(return_value="7")
        from tezemoji.modules.premium.application.limits import get_daily_usage

        result = await get_daily_usage(123)
    assert result == 7


@pytest.mark.asyncio
async def test_get_daily_usage_redis_miss():
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.get = AsyncMock(return_value=None)
        from tezemoji.modules.premium.application.limits import get_daily_usage

        result = await get_daily_usage(123)
    assert result == 0


@pytest.mark.asyncio
async def test_get_daily_usage_redis_failure():
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.get = AsyncMock(side_effect=ConnectionError("Redis down"))
        from tezemoji.modules.premium.application.limits import get_daily_usage

        result = await get_daily_usage(123)
    assert result == 0  # fails silently


@pytest.mark.asyncio
async def test_get_daily_usage_key_format():
    """Key must be daily:{user_id}:{YYYY-MM-DD}."""
    import datetime

    today = datetime.date.today().isoformat()
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.get = AsyncMock(return_value=None)
        from tezemoji.modules.premium.application.limits import get_daily_usage

        await get_daily_usage(42)
    mock_redis.get.assert_called_once_with(f"daily:42:{today}")


# ─── increment_daily_usage ───────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_increment_first_call_sets_ttl():
    """First increment (count==1) must set 48h TTL."""
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.incr = AsyncMock(return_value=1)
        mock_redis.expire = AsyncMock()
        from tezemoji.modules.premium.application.limits import increment_daily_usage

        result = await increment_daily_usage(99)
    assert result == 1
    mock_redis.expire.assert_called_once()
    _, ttl_arg = mock_redis.expire.call_args[0]
    assert ttl_arg == 172800  # 48 hours


@pytest.mark.asyncio
async def test_increment_subsequent_call_no_ttl():
    """Subsequent increments must NOT reset the TTL."""
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.incr = AsyncMock(return_value=5)
        mock_redis.expire = AsyncMock()
        from tezemoji.modules.premium.application.limits import increment_daily_usage

        await increment_daily_usage(99)
    mock_redis.expire.assert_not_called()


@pytest.mark.asyncio
async def test_increment_redis_failure_returns_zero():
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.incr = AsyncMock(side_effect=Exception("Redis down"))
        from tezemoji.modules.premium.application.limits import increment_daily_usage

        result = await increment_daily_usage(99)
    assert result == 0


# ─── check_limit ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_check_limit_free_user_under_limit():
    with (
        patch("tezemoji.modules.premium.application.limits.premium_repository") as mock_db,
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_db.is_premium = AsyncMock(return_value=False)
        mock_redis.get = AsyncMock(return_value="3")
        from tezemoji.modules.premium.application.limits import DAILY_FREE_LIMIT, check_limit

        allowed, used, limit = await check_limit(1)
    assert allowed is True
    assert used == 3
    assert limit == DAILY_FREE_LIMIT


@pytest.mark.asyncio
async def test_check_limit_free_user_at_limit():
    with (
        patch("tezemoji.modules.premium.application.limits.premium_repository") as mock_db,
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_db.is_premium = AsyncMock(return_value=False)
        mock_redis.get = AsyncMock(return_value="10")
        from tezemoji.modules.premium.application.limits import DAILY_FREE_LIMIT, check_limit

        allowed, used, _limit = await check_limit(1)
    assert allowed is False
    assert used == DAILY_FREE_LIMIT


@pytest.mark.asyncio
async def test_check_limit_free_user_over_limit():
    with (
        patch("tezemoji.modules.premium.application.limits.premium_repository") as mock_db,
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_db.is_premium = AsyncMock(return_value=False)
        mock_redis.get = AsyncMock(return_value="15")
        from tezemoji.modules.premium.application.limits import check_limit

        allowed, _, _ = await check_limit(1)
    assert allowed is False


@pytest.mark.asyncio
async def test_check_limit_premium_user_always_allowed():
    with (
        patch("tezemoji.modules.premium.application.limits.premium_repository") as mock_db,
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_db.is_premium = AsyncMock(return_value=True)
        mock_redis.get = AsyncMock(return_value="99")  # way over free limit
        from tezemoji.modules.premium.application.limits import check_limit

        allowed, used, limit = await check_limit(1)
    assert allowed is True
    assert limit == -1  # unlimited sentinel
    assert used == 99


@pytest.mark.asyncio
async def test_check_limit_free_user_zero_usage():
    with (
        patch("tezemoji.modules.premium.application.limits.premium_repository") as mock_db,
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_db.is_premium = AsyncMock(return_value=False)
        mock_redis.get = AsyncMock(return_value=None)
        from tezemoji.modules.premium.application.limits import check_limit

        allowed, used, _ = await check_limit(1)
    assert allowed is True
    assert used == 0


# ─── build_premium_keyboard ──────────────────────────────────────────────────


def test_build_premium_keyboard_has_three_rows():
    from tezemoji.modules.premium.application.limits import build_premium_keyboard

    kb = build_premium_keyboard("uz")
    assert len(kb.inline_keyboard) == 3


def test_build_premium_keyboard_callback_data():
    from tezemoji.modules.premium.application.limits import build_premium_keyboard

    kb = build_premium_keyboard("uz")
    callbacks = [row[0].callback_data for row in kb.inline_keyboard]
    assert "buy:monthly" in callbacks
    assert "buy:halfyear" in callbacks
    assert "buy:yearly" in callbacks


def test_build_premium_keyboard_stars_in_labels():
    from tezemoji.modules.premium.application.limits import build_premium_keyboard

    kb = build_premium_keyboard("uz")
    labels = [row[0].text for row in kb.inline_keyboard]
    assert any("99" in t for t in labels)
    assert any("499" in t for t in labels)
    assert any("899" in t for t in labels)
