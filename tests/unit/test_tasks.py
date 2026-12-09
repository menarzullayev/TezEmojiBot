from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tezemoji.runtime.tasks import (
    _async_dispatch_broadcasts,
    _async_process_video,
    _async_segmented_broadcast,
    _edit_or_send,
    _publish_sticker_converted,
    _redis_cache,
    execute_segmented_broadcast_task,
)


@pytest.mark.asyncio
async def test_execute_segmented_broadcast_task():
    with patch("tezemoji.runtime.tasks.run_async_task") as mock_run:
        # Signature check says: (payloads_by_lang, grouped_users, admin_id)
        # Bypassing Celery decorator injection by calling .run directly with 3 args
        execute_segmented_broadcast_task.run({}, {}, 1)
        mock_run.assert_called()


@pytest.mark.asyncio
async def test_async_dispatch_broadcasts():
    mock_redis = MagicMock()
    mock_broadcast_repo = AsyncMock()
    mock_user_repo = AsyncMock()
    mock_admin_service = MagicMock()
    mock_admin_service.execute_broadcast = AsyncMock(return_value={"success": 10, "failed": 2})

    mock_broadcast_repo.get_pending_broadcasts = AsyncMock(
        return_value=[{"id": 1, "payload": {"text": "hello"}}]
    )
    mock_user_repo.get_all_active_user_ids = AsyncMock(return_value=[1, 2, 3])

    mock_pending = [{"id": 1, "payload": {"text": "hello"}}]
    with (
        patch("tezemoji.runtime.tasks.Bot") as mock_bot_class,
        patch(
            "tezemoji.infrastructure.db.repositories.broadcast_repository.get_pending_broadcasts",
            AsyncMock(return_value=mock_pending),
        ) as mock_get_pending,
        patch(
            "tezemoji.infrastructure.db.repositories.broadcast_repository.mark_broadcast_running",
            AsyncMock(),
        ) as mock_mark_running,
        patch(
            "tezemoji.infrastructure.db.repositories.broadcast_repository.mark_broadcast_done",
            AsyncMock(),
        ) as mock_mark_done,
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_all_active_user_ids",
            AsyncMock(return_value=[1, 2, 3]),
        ),
        patch(
            "tezemoji.infrastructure.container.container.admin_service",
            return_value=mock_admin_service,
        ),
    ):
        mock_bot = MagicMock()
        mock_bot.session.close = AsyncMock()
        mock_bot_class.return_value = mock_bot

        await _async_dispatch_broadcasts(mock_redis)

    mock_get_pending.assert_called_once()
    mock_mark_running.assert_called_with(1)
    mock_admin_service.execute_broadcast.assert_called_once()
    mock_mark_done.assert_called_with(1, 10, 2)
    mock_bot.session.close.assert_called_once()


@pytest.mark.asyncio
async def test_async_segmented_broadcast():
    mock_redis = AsyncMock()
    mock_redis.sismember = AsyncMock(return_value=False)  # nobody reached yet
    payloads_by_lang = {"uz": {"type": "text", "text": "salom"}}
    grouped_users = {"uz": [1, 2]}
    admin_id = 999
    task_id = "task_123"

    mock_admin_service = MagicMock()
    mock_admin_service.pre_process_broadcast_payloads = MagicMock(
        return_value={
            "uz": {"type": "text", "text": "salom", "file_id": None, "entities": None, "kb": None}
        }
    )

    with (
        patch("tezemoji.runtime.tasks.Bot") as mock_bot_class,
        patch(
            "tezemoji.infrastructure.container.container.admin_service",
            return_value=mock_admin_service,
        ),
        patch("asyncio.sleep", AsyncMock()),
    ):  # Speed up tests
        mock_bot = AsyncMock()
        mock_bot.session.close = AsyncMock()
        mock_bot_class.return_value = mock_bot

        await _async_segmented_broadcast(
            mock_redis, payloads_by_lang, grouped_users, admin_id, task_id
        )

    assert mock_bot.send_message.call_count == 2
    mock_redis.setex.assert_called()
    mock_bot.session.close.assert_called_once()


@pytest.mark.asyncio
async def test_edit_or_send_edits():
    bot = AsyncMock()
    await _edit_or_send(bot, 123, 456, "test")
    bot.edit_message_text.assert_called_once()
    bot.send_message.assert_not_called()


@pytest.mark.asyncio
async def test_edit_or_send_sends_on_fail():
    bot = AsyncMock()
    bot.edit_message_text.side_effect = Exception("fail")
    await _edit_or_send(bot, 123, 456, "test")
    bot.send_message.assert_called_once()


@pytest.mark.asyncio
async def test_publish_sticker_converted():
    with patch("tezemoji.runtime.tasks.get_event_bus") as mock_bus_func:
        mock_bus = AsyncMock()
        mock_bus_func.return_value = mock_bus
        await _publish_sticker_converted(123, "emoji_id", "gif", "high")
        mock_bus.publish.assert_called_once()


@pytest.mark.asyncio
async def test_redis_cache():
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.setex = AsyncMock()
        await _redis_cache("emoji_123", "gif", "file_abc")
        mock_redis.setex.assert_called_once()


@pytest.mark.asyncio
async def test_async_process_video_simple():
    mock_redis = MagicMock()
    with (
        patch("tezemoji.runtime.tasks.Bot") as mock_bot_class,
        patch(
            "tezemoji.modules.processing.infrastructure.processor.create_workspace",
            return_value="/tmp/ws",
        ),
        patch(
            "tezemoji.runtime.tasks.processing_service.convert_video_message",
            AsyncMock(return_value=(True, "/tmp/ws/out.webm")),
        ),
        patch("os.path.exists", return_value=True),
        patch("shutil.rmtree"),
        patch("tezemoji.runtime.tasks.FSInputFile"),
    ):
        mock_bot = AsyncMock()
        mock_bot.session.close = AsyncMock()
        mock_bot_class.return_value = mock_bot

        await _async_process_video(mock_redis, 123, 456, "file_id", "uz")

    mock_bot.send_document.assert_called_once()
