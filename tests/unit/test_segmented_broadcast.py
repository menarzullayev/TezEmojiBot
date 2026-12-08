from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot

from tezemoji.modules.admin.application.admin_service import AdminService


@pytest.fixture
def admin_service():
    return AdminService(MagicMock(), MagicMock(), MagicMock(), MagicMock())


@pytest.mark.asyncio
async def test_execute_segmented_broadcast_success(admin_service):
    bot = AsyncMock(spec=Bot)
    bot.send_message = AsyncMock()

    payloads = {
        "uz": {"type": "text", "text": "Uzbek text", "buttons": []},
        "ru": {"type": "text", "text": "Russian text", "buttons": []},
    }

    grouped_users = {
        "uz": [1, 2],
        "ru": [3],
        "tr": [4],  # fallback to uz
    }

    result = await admin_service.execute_segmented_broadcast(bot, payloads, grouped_users)

    assert result["success"] == 4
    assert result["failed"] == 0
    assert result["total"] == 4
    assert bot.send_message.call_count == 4


@pytest.mark.asyncio
async def test_execute_segmented_broadcast_photo(admin_service):
    bot = AsyncMock(spec=Bot)
    bot.send_photo = AsyncMock()

    payloads = {
        "uz": {"type": "photo", "text": "Uzbek text", "file_id": "photo_id", "buttons": []},
    }
    grouped_users = {"uz": [1]}

    result = await admin_service.execute_segmented_broadcast(bot, payloads, grouped_users)
    assert result["success"] == 1
    assert bot.send_photo.call_count == 1


@pytest.mark.asyncio
async def test_execute_segmented_broadcast_video(admin_service):
    bot = AsyncMock(spec=Bot)
    bot.send_video = AsyncMock()

    payloads = {
        "uz": {"type": "video", "text": "Uzbek text", "file_id": "video_id", "buttons": []},
    }
    grouped_users = {"uz": [1]}

    result = await admin_service.execute_segmented_broadcast(bot, payloads, grouped_users)
    assert result["success"] == 1
    assert bot.send_video.call_count == 1


@pytest.mark.asyncio
async def test_execute_segmented_broadcast_failure(admin_service):
    bot = AsyncMock(spec=Bot)
    bot.send_message = AsyncMock(side_effect=Exception("Failed"))

    payloads = {
        "uz": {"type": "text", "text": "Uzbek text", "buttons": []},
    }
    grouped_users = {"uz": [1]}

    result = await admin_service.execute_segmented_broadcast(bot, payloads, grouped_users)
    assert result["success"] == 0
    assert result["failed"] == 1
