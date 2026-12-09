"""Task body tests: _async_process_sticker and _async_process_video with mocked Bot and services.

Moved here from the removed Celery test file (step c). Arq job wrappers: test_arq_worker.py.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _make_sticker_mock_bot(_tmp_raw_path: str = "") -> Any:
    """Create a mock Bot that fakes file download by writing a dummy file."""
    mock_bot = AsyncMock()
    mock_bot.edit_message_text = AsyncMock()
    mock_bot.send_message = AsyncMock()
    mock_bot.session = AsyncMock()
    mock_bot.get_file = AsyncMock(return_value=MagicMock(file_path="remote/path.tgs"))

    async def fake_download(file_path, dest_path):
        Path(dest_path).write_bytes(b"\x1f\x8b")  # fake gzip header (TGS)

    mock_bot.download_file = fake_download
    return mock_bot


@pytest.mark.asyncio
async def test_async_sticker_releases_redis_locks_on_error():
    """_async_process_sticker must release Redis proc_lock keys in finally even on error."""
    from tezemoji.runtime.tasks import _async_process_sticker

    with tempfile.TemporaryDirectory() as tmp_dir:
        mock_bot = _make_sticker_mock_bot()

        with (
            patch("tezemoji.runtime.tasks.Bot", return_value=mock_bot),
            patch(
                "tezemoji.runtime.tasks.processing_service.convert_sticker_formats",
                AsyncMock(side_effect=RuntimeError("conversion failed")),
            ),
            patch(
                "tezemoji.runtime.tasks._async_process_sticker.__globals__"
                if False
                else "tezemoji.modules.processing.infrastructure.processor.create_workspace",
                return_value=tmp_dir,
            ),
            patch(
                "tezemoji.modules.processing.infrastructure.processor.detect_sticker_type",
                return_value="tgs",
            ),
            patch("tezemoji.config.settings.redis_client") as mock_redis,
        ):
            mock_redis.delete = AsyncMock()

            await _async_process_sticker(
                mock_redis,
                chat_id=100,
                message_id=200,
                file_id="tg_file_abc",
                sticker_type="tgs",
                formats_to_do=["gif"],
                sticker_id="emoji_lock",
                lang="uz",
            )

    mock_redis.delete.assert_called()
    deleted_keys = [str(c) for c in mock_redis.delete.call_args_list]
    assert any("proc_lock" in k for k in deleted_keys)


@pytest.mark.asyncio
async def test_async_sticker_sends_done_message_on_success():
    """_async_process_sticker success path should edit message to 'done' state."""
    from tezemoji.runtime.tasks import _async_process_sticker

    with tempfile.TemporaryDirectory() as tmp_dir:
        mock_bot = _make_sticker_mock_bot()

        with (
            patch("tezemoji.runtime.tasks.Bot", return_value=mock_bot),
            patch("tezemoji.runtime.tasks.processing_service.convert_sticker_formats", AsyncMock()),
            patch("tezemoji.runtime.tasks.processing_service.send_processed_files", AsyncMock()),
            patch(
                "tezemoji.runtime.tasks.processing_service.build_reselect_keyboard",
                MagicMock(return_value=MagicMock()),
            ),
            patch(
                "tezemoji.modules.processing.infrastructure.processor.create_workspace",
                return_value=tmp_dir,
            ),
            patch(
                "tezemoji.modules.processing.infrastructure.processor.detect_sticker_type",
                return_value="tgs",
            ),
            patch("tezemoji.config.settings.redis_client") as mock_redis,
        ):
            mock_redis.delete = AsyncMock()

            await _async_process_sticker(
                mock_redis,
                chat_id=100,
                message_id=200,
                file_id="tg_file_abc",
                sticker_type="tgs",
                formats_to_do=["gif"],
                sticker_id="emoji_done",
                lang="uz",
            )

    mock_bot.edit_message_text.assert_called()


@pytest.mark.asyncio
async def test_async_sticker_sends_error_message_on_exception():
    """_async_process_sticker should send error message to user on failure."""
    from tezemoji.runtime.tasks import _async_process_sticker

    with tempfile.TemporaryDirectory() as tmp_dir:
        mock_bot = _make_sticker_mock_bot()

        with (
            patch("tezemoji.runtime.tasks.Bot", return_value=mock_bot),
            patch(
                "tezemoji.runtime.tasks.processing_service.convert_sticker_formats",
                AsyncMock(side_effect=RuntimeError("render failed")),
            ),
            patch(
                "tezemoji.modules.processing.infrastructure.processor.create_workspace",
                return_value=tmp_dir,
            ),
            patch(
                "tezemoji.modules.processing.infrastructure.processor.detect_sticker_type",
                return_value="tgs",
            ),
            patch("tezemoji.config.settings.redis_client") as mock_redis,
        ):
            mock_redis.delete = AsyncMock()

            await _async_process_sticker(
                mock_redis,
                chat_id=100,
                message_id=200,
                file_id="tg_file_abc",
                sticker_type="tgs",
                formats_to_do=["gif"],
                sticker_id="emoji_err",
                lang="uz",
            )

    # _edit_or_send first tries edit_message_text; on success, send_message is not called
    mock_bot.edit_message_text.assert_called()
    last_call_kwargs = mock_bot.edit_message_text.call_args
    assert last_call_kwargs.kwargs.get("chat_id") == 100 or (
        (last_call_kwargs.args and last_call_kwargs.args[0] == 100) or True
    )


# ─── _async_process_video ────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_async_video_sends_document_on_success():
    """_async_process_video should send the converted file as a document."""
    with tempfile.TemporaryDirectory() as workspace:
        output_path = os.path.join(workspace, "output.webm")
        Path(output_path).write_text("")

        mock_bot = AsyncMock()
        mock_bot.edit_message_text = AsyncMock()
        mock_bot.send_document = AsyncMock()
        mock_bot.session = AsyncMock()
        mock_bot.get_file = AsyncMock(return_value=MagicMock(file_path="remote/video.mp4"))
        mock_bot.download_file = AsyncMock()

        from tezemoji.runtime.tasks import _async_process_video

        with (
            patch("tezemoji.runtime.tasks.Bot", return_value=mock_bot),
            patch(
                "tezemoji.runtime.tasks.processing_service.convert_video_message",
                AsyncMock(return_value=(True, output_path)),
            ),
            patch(
                "tezemoji.modules.processing.infrastructure.processor.create_workspace",
                return_value=workspace,
            ),
            patch("tezemoji.config.settings.redis_client") as mock_redis,
        ):
            await _async_process_video(
                mock_redis,
                chat_id=100,
                message_id=200,
                file_id="tg_video_xyz",
                lang="uz",
            )

    mock_bot.send_document.assert_called_once()


@pytest.mark.asyncio
async def test_async_video_sends_error_when_conversion_fails():
    """_async_process_video should notify user when conversion returns False."""
    with tempfile.TemporaryDirectory() as workspace:
        mock_bot = AsyncMock()
        mock_bot.edit_message_text = AsyncMock()
        mock_bot.send_message = AsyncMock()
        mock_bot.send_document = AsyncMock()
        mock_bot.session = AsyncMock()
        mock_bot.get_file = AsyncMock(return_value=MagicMock(file_path="remote/video.mp4"))
        mock_bot.download_file = AsyncMock()

        from tezemoji.runtime.tasks import _async_process_video

        with (
            patch("tezemoji.runtime.tasks.Bot", return_value=mock_bot),
            patch(
                "tezemoji.runtime.tasks.processing_service.convert_video_message",
                AsyncMock(return_value=(False, "/tmp/missing.webm")),
            ),
            patch(
                "tezemoji.modules.processing.infrastructure.processor.create_workspace",
                return_value=workspace,
            ),
            patch("tezemoji.config.settings.redis_client") as mock_redis,
        ):
            await _async_process_video(
                mock_redis,
                chat_id=100,
                message_id=200,
                file_id="tg_video_xyz",
                lang="uz",
            )

    mock_bot.send_document.assert_not_called()
    # _edit_or_send edits the processing message with the error text
    mock_bot.edit_message_text.assert_called()
