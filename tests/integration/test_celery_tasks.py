"""Integration tests for Celery task functions."""

from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from celery.exceptions import SoftTimeLimitExceeded

# ─── process_sticker_task ────────────────────────────────────────────────────

def _closing_runner(coro_func, *args, **kwargs):
    """run_async_task replacement that doesn't execute the coroutine body."""
    return None


def test_sticker_task_invokes_async_runner():
    """process_sticker_task should delegate to run_async_task exactly once."""
    from tezemoji.runtime.tasks import process_sticker_task

    with patch("tezemoji.runtime.tasks.run_async_task", side_effect=_closing_runner) as mock_run, \
         patch("tezemoji.runtime.tasks.tasks_total") as mock_total, \
         patch("tezemoji.runtime.tasks.task_duration_seconds") as mock_dur:
        mock_total.labels.return_value.inc = MagicMock()
        mock_dur.labels.return_value.observe = MagicMock()

        process_sticker_task.run(
            chat_id=100, message_id=200, sticker_type="tgs",
            raw_path="/tmp/raw.tgs", formats_to_do=["gif"],
            sticker_id="emoji_123", workspace="/tmp/ws", lang="uz",
        )

    mock_run.assert_called_once()
    mock_total.labels.assert_called_with(task_type="sticker", status="success")
    mock_dur.labels.assert_called_with(task_type="sticker")


def test_sticker_task_cleans_workspace_on_timeout():
    """SoftTimeLimitExceeded should remove the workspace directory."""
    workspace = tempfile.mkdtemp()
    from tezemoji.runtime.tasks import process_sticker_task

    with patch("tezemoji.runtime.tasks.run_async_task",
               side_effect=SoftTimeLimitExceeded()), \
         patch("tezemoji.runtime.tasks.tasks_total") as mock_total:
        mock_total.labels.return_value.inc = MagicMock()

        with pytest.raises(SoftTimeLimitExceeded):
            process_sticker_task.run(
                chat_id=100, message_id=200, sticker_type="tgs",
                raw_path=os.path.join(workspace, "raw.tgs"),
                formats_to_do=["gif"], sticker_id="e1",
                workspace=workspace, lang="uz",
            )

    assert not os.path.exists(workspace), "Workspace should be cleaned up on timeout"
    mock_total.labels.assert_called_with(task_type="sticker", status="timeout")


def test_sticker_task_labels_error_on_exception():
    """Generic exception should label task as 'error' and re-raise."""
    from tezemoji.runtime.tasks import process_sticker_task

    with patch("tezemoji.runtime.tasks.run_async_task",
               side_effect=RuntimeError("processing failed")), \
         patch("tezemoji.runtime.tasks.tasks_total") as mock_total:
        mock_total.labels.return_value.inc = MagicMock()

        with pytest.raises(RuntimeError):
            process_sticker_task.run(
                chat_id=100, message_id=200, sticker_type="tgs",
                raw_path="/tmp/r.tgs", formats_to_do=["gif"],
                sticker_id="e1", workspace="/tmp/ws", lang="uz",
            )

    mock_total.labels.assert_called_with(task_type="sticker", status="error")


# ─── process_video_to_webm_task ──────────────────────────────────────────────

def test_video_task_invokes_async_runner():
    """process_video_to_webm_task should delegate to run_async_task once."""
    from tezemoji.runtime.tasks import process_video_to_webm_task

    with patch("tezemoji.runtime.tasks.run_async_task", side_effect=_closing_runner) as mock_run, \
         patch("tezemoji.runtime.tasks.tasks_total") as mock_total, \
         patch("tezemoji.runtime.tasks.task_duration_seconds") as mock_dur:
        mock_total.labels.return_value.inc = MagicMock()
        mock_dur.labels.return_value.observe = MagicMock()

        process_video_to_webm_task.run(
            chat_id=100, message_id=200,
            raw_path="/tmp/raw.mp4", workspace="/tmp/ws", lang="uz",
        )

    mock_run.assert_called_once()
    mock_total.labels.assert_called_with(task_type="video", status="success")


def test_video_task_cleans_workspace_on_timeout():
    """SoftTimeLimitExceeded on video task should remove workspace."""
    workspace = tempfile.mkdtemp()
    from tezemoji.runtime.tasks import process_video_to_webm_task

    with patch("tezemoji.runtime.tasks.run_async_task",
               side_effect=SoftTimeLimitExceeded()), \
         patch("tezemoji.runtime.tasks.tasks_total") as mock_total:
        mock_total.labels.return_value.inc = MagicMock()

        with pytest.raises(SoftTimeLimitExceeded):
            process_video_to_webm_task.run(
                chat_id=100, message_id=200,
                raw_path=os.path.join(workspace, "raw.mp4"),
                workspace=workspace, lang="uz",
            )

    assert not os.path.exists(workspace)
    mock_total.labels.assert_called_with(task_type="video", status="timeout")


def test_video_task_labels_error_on_exception():
    """Generic exception on video task should be labeled 'error'."""
    from tezemoji.runtime.tasks import process_video_to_webm_task

    with patch("tezemoji.runtime.tasks.run_async_task",
               side_effect=ValueError("bad video")), \
         patch("tezemoji.runtime.tasks.tasks_total") as mock_total:
        mock_total.labels.return_value.inc = MagicMock()

        with pytest.raises(ValueError):
            process_video_to_webm_task.run(
                chat_id=100, message_id=200,
                raw_path="/tmp/r.mp4", workspace="/tmp/ws", lang="uz",
            )

    mock_total.labels.assert_called_with(task_type="video", status="error")


# ─── _async_process_sticker ──────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_async_sticker_releases_redis_locks_on_error():
    """_async_process_sticker must release Redis proc_lock keys in finally even on error."""
    from tezemoji.runtime.tasks import _async_process_sticker

    mock_bot = AsyncMock()
    mock_bot.edit_message_text = AsyncMock()
    mock_bot.send_message = AsyncMock()
    mock_bot.session = AsyncMock()

    with patch("tezemoji.runtime.tasks.Bot", return_value=mock_bot), \
         patch("tezemoji.runtime.tasks.processing_service.convert_sticker_formats",
               AsyncMock(side_effect=RuntimeError("conversion failed"))), \
         patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.delete = AsyncMock()

        await _async_process_sticker(
            mock_redis,
            chat_id=100, message_id=200, sticker_type="tgs",
            raw_path="/tmp/raw.tgs", formats_to_do=["gif"],
            sticker_id="emoji_lock", workspace="/tmp/ws", lang="uz",
        )

    # Finally block must delete proc_lock keys
    mock_redis.delete.assert_called()
    deleted_keys = [str(c) for c in mock_redis.delete.call_args_list]
    assert any("proc_lock" in k for k in deleted_keys)


@pytest.mark.asyncio
async def test_async_sticker_sends_done_message_on_success():
    """_async_process_sticker success path should edit message to 'done' state."""
    from tezemoji.runtime.tasks import _async_process_sticker

    mock_bot = AsyncMock()
    mock_bot.edit_message_text = AsyncMock()
    mock_bot.send_message = AsyncMock()
    mock_bot.session = AsyncMock()

    with patch("tezemoji.runtime.tasks.Bot", return_value=mock_bot), \
         patch("tezemoji.runtime.tasks.processing_service.convert_sticker_formats", AsyncMock()), \
         patch("tezemoji.runtime.tasks.processing_service.send_processed_files", AsyncMock()), \
         patch("tezemoji.runtime.tasks.processing_service.build_reselect_keyboard",
               MagicMock(return_value=MagicMock())), \
         patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.delete = AsyncMock()

        await _async_process_sticker(
            mock_redis,
            chat_id=100, message_id=200, sticker_type="tgs",
            raw_path="/tmp/raw.tgs", formats_to_do=["gif"],
            sticker_id="emoji_done", workspace="/tmp/ws", lang="uz",
        )

    mock_bot.edit_message_text.assert_called()


@pytest.mark.asyncio
async def test_async_sticker_sends_error_message_on_exception():
    """_async_process_sticker should send error message to user on failure."""
    from tezemoji.runtime.tasks import _async_process_sticker

    mock_bot = AsyncMock()
    mock_bot.edit_message_text = AsyncMock()
    mock_bot.send_message = AsyncMock()
    mock_bot.session = AsyncMock()

    with patch("tezemoji.runtime.tasks.Bot", return_value=mock_bot), \
         patch("tezemoji.runtime.tasks.processing_service.convert_sticker_formats",
               AsyncMock(side_effect=RuntimeError("render failed"))), \
         patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.delete = AsyncMock()

        await _async_process_sticker(
            mock_redis,
            chat_id=100, message_id=200, sticker_type="tgs",
            raw_path="/tmp/raw.tgs", formats_to_do=["gif"],
            sticker_id="emoji_err", workspace="/tmp/ws", lang="uz",
        )

    mock_bot.send_message.assert_called_once()
    call_kwargs = mock_bot.send_message.call_args
    assert call_kwargs[0][0] == 100  # chat_id


# ─── _async_process_video ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_async_video_sends_document_on_success():
    """_async_process_video should send the converted file as a document."""
    import tempfile
    workspace = tempfile.mkdtemp()
    output_path = os.path.join(workspace, "output.webm")
    await asyncio.to_thread(Path(output_path).write_text, "")  # create dummy output file

    from tezemoji.runtime.tasks import _async_process_video

    mock_bot = AsyncMock()
    mock_bot.edit_message_text = AsyncMock()
    mock_bot.send_document = AsyncMock()
    mock_bot.session = AsyncMock()

    with patch("tezemoji.runtime.tasks.Bot", return_value=mock_bot), \
         patch("tezemoji.runtime.tasks.processing_service.convert_video_message",
               AsyncMock(return_value=(True, output_path))), \
         patch("tezemoji.config.settings.redis_client") as mock_redis:

        await _async_process_video(
            mock_redis,
            chat_id=100, message_id=200,
            raw_path=os.path.join(workspace, "raw.mp4"),
            workspace=workspace, lang="uz",
        )

    mock_bot.send_document.assert_called_once()
    # Cleanup
    import shutil
    if os.path.exists(workspace):
        shutil.rmtree(workspace)


@pytest.mark.asyncio
async def test_async_video_sends_error_when_conversion_fails():
    """_async_process_video should notify user when conversion returns False."""
    from tezemoji.runtime.tasks import _async_process_video

    mock_bot = AsyncMock()
    mock_bot.edit_message_text = AsyncMock()
    mock_bot.send_message = AsyncMock()
    mock_bot.send_document = AsyncMock()
    mock_bot.session = AsyncMock()

    with patch("tezemoji.runtime.tasks.Bot", return_value=mock_bot), \
         patch("tezemoji.runtime.tasks.processing_service.convert_video_message",
               AsyncMock(return_value=(False, "/tmp/missing.webm"))), \
         patch("tezemoji.config.settings.redis_client") as mock_redis:

        await _async_process_video(
            mock_redis,
            chat_id=100, message_id=200,
            raw_path="/tmp/raw.mp4",
            workspace="/tmp/ws", lang="uz",
        )

    mock_bot.send_document.assert_not_called()
    mock_bot.send_message.assert_called_once()
