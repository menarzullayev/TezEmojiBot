from __future__ import annotations

import os
import shutil
from unittest.mock import AsyncMock, patch

import pytest

from tezemoji.modules.processing.infrastructure.processor import (
    convert_video_to_webm,
    create_workspace,
    detect_sticker_type,
    get_branded_filename,
    process_webm_to_raster,
)


def test_create_workspace_returns_existing_dir():
    path = create_workspace()
    assert os.path.exists(path)
    assert os.path.isdir(path)
    shutil.rmtree(path)
    assert not os.path.exists(path)


def test_workspace_uniqueness():
    path1 = create_workspace()
    path2 = create_workspace()
    assert path1 != path2
    shutil.rmtree(path1)
    shutil.rmtree(path2)


def test_get_branded_filename():
    name = get_branded_filename("abc123", "gif")
    assert name.endswith(".gif")
    assert "abc123" in name
    assert "@TezEmojiBot" in name


def test_get_branded_filename_cleans_dashes():
    name = get_branded_filename("abc-def", "mp4")
    assert "-" not in name
    assert "abc_def" in name


def test_detect_sticker_type_tgs(tmp_path):
    """A gzip-header file should be detected as TGS."""
    tgs_file = tmp_path / "test.tgs"
    tgs_file.write_bytes(b"\x1f\x8b" + b"\x00" * 10)
    assert detect_sticker_type(str(tgs_file)) == "tgs"


def test_detect_sticker_type_webm(tmp_path):
    """Non-gzip file should be detected as WEBM."""
    webm_file = tmp_path / "test.webm"
    webm_file.write_bytes(b"\x1a\x45\xdf\xa3" + b"\x00" * 10)
    assert detect_sticker_type(str(webm_file)) == "webm"


@pytest.mark.asyncio
async def test_convert_video_to_webm_ffmpeg_args():
    """FFmpeg should be called with VP9 codec and correct input/output."""
    mock_process = AsyncMock()
    mock_process.communicate = AsyncMock(return_value=(b"", b""))
    mock_process.returncode = 0

    with patch("asyncio.create_subprocess_exec", return_value=mock_process) as mock_exec:
        success = await convert_video_to_webm("input.mp4", "output.webm")

    assert success is True
    args = mock_exec.call_args[0]
    assert args[0] == "ffmpeg"
    assert "input.mp4" in args
    assert "output.webm" in args
    assert "libvpx-vp9" in args


@pytest.mark.asyncio
async def test_convert_video_to_webm_ffmpeg_failure():
    """FFmpeg non-zero exit should return False."""
    mock_process = AsyncMock()
    mock_process.communicate = AsyncMock(return_value=(b"", b"error"))
    mock_process.returncode = 1

    with patch("asyncio.create_subprocess_exec", return_value=mock_process):
        success = await convert_video_to_webm("bad.mp4", "out.webm")

    assert success is False


@pytest.mark.asyncio
async def test_process_webm_to_raster_calls_ffmpeg_twice():
    """process_webm_to_raster must invoke FFmpeg exactly twice (GIF + WebP)."""
    mock_process = AsyncMock()
    mock_process.communicate = AsyncMock(return_value=(b"", b""))
    mock_process.returncode = 0

    with patch("asyncio.create_subprocess_exec", return_value=mock_process) as mock_exec:
        await process_webm_to_raster("input.webm", "out.gif", "out.webp")

    assert mock_exec.call_count == 2
    gif_args = str(mock_exec.call_args_list[0].args)
    webp_args = str(mock_exec.call_args_list[1].args)
    assert "palettegen" in gif_args
    assert "out.gif" in gif_args
    assert "out.webp" in webp_args


def test_middleware_throttling_exempts_start():
    """ThrottlingMiddleware should not rate-limit /start command."""
    from tezemoji.presentation.bot.middleware.throttling import ThrottlingMiddleware

    mw = ThrottlingMiddleware()
    assert "/start" in mw.EXEMPT_COMMANDS
    assert "/help" in mw.EXEMPT_COMMANDS
    assert "/lang" in mw.EXEMPT_COMMANDS
