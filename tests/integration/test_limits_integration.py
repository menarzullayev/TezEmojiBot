from __future__ import annotations

"""Integration tests for limits module and manager task lifecycle."""
import asyncio
from unittest.mock import AsyncMock, patch

import pytest

# ─── check_limit integration ─────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_check_limit_free_user_under_limit():
    """Free user with usage below 10 should be allowed."""
    with (
        patch(
            "tezemoji.modules.premium.application.limits.premium_repository.is_premium",
            AsyncMock(return_value=False),
        ),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.get = AsyncMock(return_value="3")

        from tezemoji.modules.premium.application.limits import check_limit

        allowed, used, limit = await check_limit(1)

    assert allowed is True
    assert used == 3
    assert limit == 10


@pytest.mark.asyncio
async def test_check_limit_free_user_at_limit():
    """Free user at exactly the daily limit (10) should be denied."""
    with (
        patch(
            "tezemoji.modules.premium.application.limits.premium_repository.is_premium",
            AsyncMock(return_value=False),
        ),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.get = AsyncMock(return_value="10")

        from tezemoji.modules.premium.application.limits import check_limit

        allowed, used, limit = await check_limit(1)

    assert allowed is False
    assert used == 10
    assert limit == 10


@pytest.mark.asyncio
async def test_check_limit_free_user_over_limit():
    """Free user over the daily limit should also be denied."""
    with (
        patch(
            "tezemoji.modules.premium.application.limits.premium_repository.is_premium",
            AsyncMock(return_value=False),
        ),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.get = AsyncMock(return_value="15")

        from tezemoji.modules.premium.application.limits import check_limit

        allowed, used, limit = await check_limit(1)

    assert allowed is False
    assert used == 15


@pytest.mark.asyncio
async def test_check_limit_premium_user_always_allowed():
    """Premium user should always receive allowed=True and limit=-1 (unlimited)."""
    with (
        patch(
            "tezemoji.modules.premium.application.limits.premium_repository.is_premium",
            AsyncMock(return_value=True),
        ),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.get = AsyncMock(return_value="99")

        from tezemoji.modules.premium.application.limits import check_limit

        allowed, used, limit = await check_limit(42)

    assert allowed is True
    assert limit == -1


@pytest.mark.asyncio
async def test_check_limit_delegates_premium_check_to_repository():
    """check_limit must call premium_repository.is_premium with correct user_id."""
    mock_is_premium = AsyncMock(return_value=False)
    with (
        patch(
            "tezemoji.modules.premium.application.limits.premium_repository.is_premium",
            mock_is_premium,
        ),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.get = AsyncMock(return_value="0")

        from tezemoji.modules.premium.application.limits import check_limit

        await check_limit(777)

    mock_is_premium.assert_called_once_with(777)


@pytest.mark.asyncio
async def test_check_limit_redis_error_returns_zero_usage():
    """Redis error in get_daily_usage should default to 0 (fail-open)."""
    with (
        patch(
            "tezemoji.modules.premium.application.limits.premium_repository.is_premium",
            AsyncMock(return_value=False),
        ),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.get = AsyncMock(side_effect=Exception("Redis down"))

        from tezemoji.modules.premium.application.limits import check_limit

        allowed, used, limit = await check_limit(1)

    assert used == 0
    assert allowed is True  # 0 < DAILY_FREE_LIMIT=10


# ─── increment_daily_usage integration ──────────────────────────────────────


@pytest.mark.asyncio
async def test_increment_sets_ttl_on_first_call():
    """First increment of the day must set a 48-hour TTL."""
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.incr = AsyncMock(return_value=1)
        mock_redis.expire = AsyncMock()

        from tezemoji.modules.premium.application.limits import increment_daily_usage

        count = await increment_daily_usage(1)

    assert count == 1
    mock_redis.expire.assert_called_once()
    assert mock_redis.expire.call_args[0][1] == 172800  # 48h


@pytest.mark.asyncio
async def test_increment_does_not_reset_ttl_on_subsequent_calls():
    """Subsequent increments (count > 1) must NOT call expire."""
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.incr = AsyncMock(return_value=5)
        mock_redis.expire = AsyncMock()

        from tezemoji.modules.premium.application.limits import increment_daily_usage

        count = await increment_daily_usage(1)

    assert count == 5
    mock_redis.expire.assert_not_called()


@pytest.mark.asyncio
async def test_increment_redis_error_returns_zero():
    """Redis exception during increment should return 0 (fail-open)."""
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.incr = AsyncMock(side_effect=Exception("Redis unavailable"))

        from tezemoji.modules.premium.application.limits import increment_daily_usage

        count = await increment_daily_usage(1)

    assert count == 0


@pytest.mark.asyncio
async def test_increment_key_includes_user_and_date():
    """Daily usage key must include user_id and today's date."""
    import datetime

    today = datetime.date.today().isoformat()

    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.incr = AsyncMock(return_value=1)
        mock_redis.expire = AsyncMock()

        from tezemoji.modules.premium.application.limits import increment_daily_usage

        await increment_daily_usage(42)

    key_used = mock_redis.incr.call_args[0][0]
    assert "42" in key_used
    assert today in key_used


# ─── manager task lifecycle with real asyncio tasks ──────────────────────────


@pytest.mark.asyncio
async def test_manager_register_cancels_running_task():
    """Registering a new task should cancel the existing running task."""
    import tezemoji.modules.shared.manager as mgr

    mgr._active_tasks.clear()

    was_cancelled = asyncio.Event()

    async def long_task():
        try:
            await asyncio.sleep(100)
        except asyncio.CancelledError:
            was_cancelled.set()
            raise

    old_task = asyncio.get_event_loop().create_task(long_task())
    mgr.register_task(1, old_task)

    new_task = asyncio.get_event_loop().create_task(asyncio.sleep(100))
    mgr.register_task(1, new_task)

    await asyncio.sleep(0.02)

    assert old_task.cancelled()
    assert mgr._active_tasks[1] is new_task

    new_task.cancel()
    try:
        await new_task
    except asyncio.CancelledError:
        pass
    mgr._active_tasks.clear()


@pytest.mark.asyncio
async def test_manager_cancel_returns_true_and_removes_task():
    """cancel_task on a running task should return True and remove it."""
    import tezemoji.modules.shared.manager as mgr

    mgr._active_tasks.clear()

    task = asyncio.get_event_loop().create_task(asyncio.sleep(100))
    mgr.register_task(2, task)

    result = mgr.cancel_task(2)

    await asyncio.sleep(0.02)

    assert result is True
    assert task.cancelled()
    assert 2 not in mgr._active_tasks
    mgr._active_tasks.clear()


@pytest.mark.asyncio
async def test_manager_unregister_does_not_cancel():
    """unregister_task should remove the task from tracking without cancelling it."""
    import tezemoji.modules.shared.manager as mgr

    mgr._active_tasks.clear()

    task = asyncio.get_event_loop().create_task(asyncio.sleep(100))
    mgr.register_task(3, task)

    mgr.unregister_task(3)

    await asyncio.sleep(0.02)

    assert not task.cancelled(), "Task should still be running after unregister"
    assert 3 not in mgr._active_tasks

    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    mgr._active_tasks.clear()


@pytest.mark.asyncio
async def test_manager_cancel_nonexistent_task_returns_false():
    """cancel_task for a user with no registered task should return False."""
    import tezemoji.modules.shared.manager as mgr

    mgr._active_tasks.clear()

    result = mgr.cancel_task(9999)

    assert result is False


@pytest.mark.asyncio
async def test_manager_multiple_users_isolated():
    """Cancelling one user's task should not affect another user's task."""
    import tezemoji.modules.shared.manager as mgr

    mgr._active_tasks.clear()

    task_a = asyncio.get_event_loop().create_task(asyncio.sleep(100))
    task_b = asyncio.get_event_loop().create_task(asyncio.sleep(100))
    mgr.register_task(10, task_a)
    mgr.register_task(20, task_b)

    mgr.cancel_task(10)

    await asyncio.sleep(0.02)

    assert task_a.cancelled()
    assert not task_b.cancelled(), "User 20's task should be unaffected"

    task_b.cancel()
    try:
        await task_b
    except asyncio.CancelledError:
        pass
    mgr._active_tasks.clear()
