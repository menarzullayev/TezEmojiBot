import asyncio
from unittest.mock import AsyncMock, patch
import pytest
from tezemoji.presentation.bot.handlers.user import process_selected_format

@pytest.mark.asyncio
async def test_duplicate_processing_concurrency(mock_bot, mock_db_conn, mock_redis):
    """
    TEST: Ikki xil foydalanuvchi bir vaqtda bitta emojini so'raganda, 
    tizim ularni parallel (va ortiqcha) qayta ishlamasligi kerak.
    """
    callback1 = AsyncMock()
    callback1.from_user.id = 1
    callback1.message.edit_text = AsyncMock()
    
    callback2 = AsyncMock()
    callback2.from_user.id = 2
    callback2.message.edit_text = AsyncMock()

    # Mock file info
    mock_db_conn.fetchrow.return_value = {"file_id": "file123", "set_name": "pack1"}
    
    # Mock bot.get_file and download_file
    mock_bot.get_file.return_value = AsyncMock(file_path="path/to/file")
    mock_bot.download_file = AsyncMock()

    # Mock Redis set to simulate atomic lock
    # First call returns True (lock acquired), second returns False (already locked)
    mock_redis.set = AsyncMock(side_effect=[True, False])

    with patch("tezemoji.presentation.bot.handlers.user.detect_sticker_type", return_value="tgs"), \
         patch("tezemoji.presentation.bot.handlers.user.resolve_output_formats", return_value=["png"]), \
         patch("tezemoji.presentation.bot.handlers.user.process_sticker_task.delay") as mock_celery:
        
        # Ikki so'rovni parallel yuboramiz
        await asyncio.gather(
            process_selected_format(callback1, mock_bot, "png", "file123", "sticker1", "uz"),
            process_selected_format(callback2, mock_bot, "png", "file123", "sticker1", "uz")
        )

        # Endi tizim parallel so'rovlarni cheklaydi
        assert mock_celery.call_count == 1, "Tizim parallel so'rovlarni cheklashi kerak edi"
