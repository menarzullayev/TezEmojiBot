from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import types

from tezemoji.presentation.bot.handlers.user import process_selected_format


@pytest.mark.asyncio
async def test_duplicate_processing_concurrency(mock_bot, mock_db_conn, mock_redis):
    """
    TEST: Ikki xil foydalanuvchi bir vaqtda bitta emojini so'raganda,
    tizim ularni parallel (va ortiqcha) qayta ishlamasligi kerak.
    """
    callback1 = AsyncMock()
    callback1.from_user.id = 1
    callback1.message = MagicMock(spec=types.Message)
    callback1.message.chat = MagicMock(id=10)
    callback1.message.edit_text = AsyncMock(return_value=AsyncMock())

    callback2 = AsyncMock()
    callback2.from_user.id = 2
    callback2.message = MagicMock(spec=types.Message)
    callback2.message.chat = MagicMock(id=10)
    callback2.message.edit_text = AsyncMock(return_value=AsyncMock())

    # Mock file info
    mock_db_conn.fetchrow.return_value = {"file_id": "file123", "set_name": "pack1"}

    # Mock bot.get_file and download_file
    mock_bot.get_file.return_value = AsyncMock(file_path="path/to/file")
    mock_bot.download_file = AsyncMock()

    # proc_lock: first call succeeds, subsequent fail (already locked)
    # idem key: always succeeds (new request window)
    _proc_lock_acquired = False

    async def smart_redis_set(key, value, **kwargs):
        nonlocal _proc_lock_acquired
        if "proc_lock" in key:
            if not _proc_lock_acquired:
                _proc_lock_acquired = True
                return True
            return None  # NX fail — already locked
        # idem: or any other key — always succeed
        return True

    mock_redis.set = smart_redis_set
    mock_redis.get = AsyncMock(return_value="processing")

    mock_task_queue = MagicMock()
    mock_task_queue.enqueue_sticker = AsyncMock()

    # Redis.get returns sticker_type for stype: key
    mock_redis.get = AsyncMock(return_value=b"tgs")

    with (
        patch(
            "tezemoji.presentation.bot.handlers.user.resolve_output_formats", return_value=["png"]
        ),
        patch(
            "tezemoji.presentation.bot.handlers.user.container.task_queue",
            return_value=mock_task_queue,
        ),
    ):
        # Ikki so'rovni parallel yuboramiz
        await asyncio.gather(
            process_selected_format(callback1, "png", "file123", "sticker1", "uz"),
            process_selected_format(callback2, "png", "file123", "sticker1", "uz"),
        )

        # Endi tizim parallel so'rovlarni cheklaydi
        assert mock_task_queue.enqueue_sticker.call_count == 1, (
            "Tizim parallel so'rovlarni cheklashi kerak edi"
        )
