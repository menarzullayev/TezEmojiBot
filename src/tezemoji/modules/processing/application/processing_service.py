from __future__ import annotations

import asyncio
import gc
import os
import shutil
from collections.abc import Awaitable, Callable

import structlog
from aiogram import Bot
from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup
from redis.asyncio import Redis

from tezemoji.config import settings as config
from tezemoji.infrastructure.db.repositories import cache_repository
from tezemoji.modules.processing.infrastructure import processor
from tezemoji.modules.shared import texts

logger = structlog.get_logger(__name__)


def build_reselect_keyboard(
    sticker_id: str,
    lang: str,
    sticker_type: str,
    set_name: str | None,
) -> InlineKeyboardMarkup:
    emoji_map = {
        "zip": config.EMOJI_TO_ID.get("FMT_ZIP"),
        "tgs": config.EMOJI_TO_ID.get("FMT_TGS"),
        "gif": config.EMOJI_TO_ID.get("FMT_GIF"),
        "webp": config.EMOJI_TO_ID.get("FMT_WEBP"),
        "mp4": config.EMOJI_TO_ID.get("FMT_MP4"),
        "png": config.EMOJI_TO_ID.get("FMT_PNG"),
        "apng": config.EMOJI_TO_ID.get("FMT_APNG"),
        "emoji": config.EMOJI_TO_ID.get("FMT_EMOJI"),
    }

    def btn(label: str, fmt: str) -> InlineKeyboardButton:
        return InlineKeyboardButton(
            text=label,
            callback_data=f"fmt:{fmt}:{sticker_id}",
            icon_custom_emoji_id=emoji_map.get(fmt),
        )

    if sticker_type == "static_webp":
        rows = [
            [btn("PNG", "png"), btn("WebP", "webp"), btn("ZIP", "zip")],
            [btn("Emoji", "emoji")],
            [
                InlineKeyboardButton(
                    text="ALL",
                    callback_data=f"fmt:all:{sticker_id}",
                    icon_custom_emoji_id=config.EMOJI_TO_ID.get("✅"),
                )
            ],
        ]
    else:
        row2 = [btn("WebP", "webp"), btn("PNG", "png"), btn("APNG", "apng")]
        if sticker_type == "tgs":
            row2.append(btn("TGS", "tgs"))
        rows = [
            [btn("ZIP", "zip"), btn("GIF", "gif"), btn("MP4", "mp4")],
            row2,
            [btn("Emoji", "emoji")],
            [
                InlineKeyboardButton(
                    text="ALL",
                    callback_data=f"fmt:all:{sticker_id}",
                    icon_custom_emoji_id=config.EMOJI_TO_ID.get("✅"),
                )
            ],
        ]

    if set_name:
        rows.append(
            [
                InlineKeyboardButton(
                    text=texts.get_text("pack_btn", lang),
                    callback_data=f"pack_preview:{set_name}",
                    icon_custom_emoji_id=config.EMOJI_TO_ID.get("📦"),
                )
            ]
        )

    return InlineKeyboardMarkup(inline_keyboard=rows)


def format_size(path: str) -> str:
    try:
        size = os.path.getsize(path)
        if size < 1024:
            return f"{size} B"
        if size < 1_048_576:
            return f"{size // 1024} KB"
        return f"{size / 1_048_576:.1f} MB"
    except Exception:
        return ""


def resolve_output_formats(sticker_type: str, fmt: str) -> list[str]:
    if fmt != "all":
        return [fmt]
    if sticker_type == "tgs":
        return ["zip", "tgs", "gif", "mp4", "webp", "png", "apng", "emoji"]
    if sticker_type == "webm":
        return ["zip", "gif", "mp4", "webp", "png", "apng", "emoji"]
    return ["png", "webp", "zip", "emoji"]


async def convert_sticker_formats(
    sticker_type: str,
    raw_path: str,
    workspace: str,
    sticker_id: str,
    formats_to_do: list[str],
    progress_cb: Callable[..., Awaitable[None]],
    quality: str = "medium",
) -> None:
    loop = asyncio.get_running_loop()
    step_size = 70 / len(formats_to_do)
    current_progress = 20.0
    size = processor.QUALITY_SIZES.get(quality, 512)

    for fmt in formats_to_do:
        current_progress += step_size
        await progress_cb(int(current_progress), fmt)
        result_path = os.path.join(workspace, processor.get_branded_filename(sticker_id, fmt))

        if sticker_type == "tgs":
            if fmt == "tgs":
                shutil.copy(raw_path, result_path)
            elif fmt == "zip":
                json_path = os.path.join(
                    workspace, processor.get_branded_filename(sticker_id, "json")
                )
                await loop.run_in_executor(
                    None, processor.process_tgs, raw_path, json_path, result_path
                )
            elif fmt in ("gif", "webp"):
                gif_path = os.path.join(
                    workspace, processor.get_branded_filename(sticker_id, "gif")
                )
                webp_path = os.path.join(
                    workspace, processor.get_branded_filename(sticker_id, "webp")
                )
                await loop.run_in_executor(
                    None, processor.export_to_raster, raw_path, gif_path, webp_path
                )
            elif fmt == "mp4":
                await loop.run_in_executor(None, processor.render_to_video, raw_path, result_path)
            elif fmt == "png":
                await loop.run_in_executor(
                    None, processor.export_tgs_frame_png_quality, raw_path, result_path, size
                )
            elif fmt == "apng":
                await loop.run_in_executor(
                    None, processor.export_tgs_to_apng, raw_path, result_path, size
                )
            elif fmt == "emoji":
                await loop.run_in_executor(
                    None, processor.export_tgs_frame_emoji, raw_path, result_path
                )
        elif sticker_type == "webm":
            if fmt == "zip":
                await loop.run_in_executor(
                    None, processor.process_webm_to_zip, raw_path, result_path
                )
            elif fmt in ("gif", "webp"):
                gif_path = os.path.join(
                    workspace, processor.get_branded_filename(sticker_id, "gif")
                )
                webp_path = os.path.join(
                    workspace, processor.get_branded_filename(sticker_id, "webp")
                )
                await processor.process_webm_to_raster(raw_path, gif_path, webp_path)
            elif fmt == "mp4":
                await processor.process_webm_to_video(raw_path, result_path)
            elif fmt == "png":
                await loop.run_in_executor(
                    None, processor.export_webm_frame_png, raw_path, result_path
                )
            elif fmt == "apng":
                await loop.run_in_executor(
                    None, processor.export_webm_to_apng, raw_path, result_path, size
                )
            elif fmt == "emoji":
                await loop.run_in_executor(
                    None, processor.export_webm_frame_emoji, raw_path, result_path
                )
        else:  # static_webp
            if fmt == "png":
                await loop.run_in_executor(
                    None, processor.export_static_to_png_quality, raw_path, result_path, size
                )
            elif fmt == "webp":
                shutil.copy(raw_path, result_path)
            elif fmt == "zip":
                await loop.run_in_executor(
                    None, processor.process_webm_to_zip, raw_path, result_path
                )
            elif fmt == "emoji":
                await loop.run_in_executor(
                    None, processor.export_static_emoji, raw_path, result_path
                )
        gc.collect()


async def send_processed_files(
    bot: Bot,
    chat_id: int,
    sticker_id: str,
    workspace: str,
    formats_to_do: list[str],
    sticker_type: str,
    redis: Redis | None = None,
    reply_to_message_id: int | None = None,
) -> None:
    for fmt in formats_to_do:
        if fmt == "tgs" and sticker_type != "tgs":
            continue
        file_path = os.path.join(workspace, processor.get_branded_filename(sticker_id, fmt))
        if not os.path.exists(file_path):
            continue
        size_str = format_size(file_path)
        caption = f".{fmt.upper()}"
        if size_str:
            caption = f"{caption} • {size_str}"
        caption = f"{caption}\n📥 @{config.BOT_USERNAME.lstrip('@')}"

        try:
            if fmt == "mp4":
                sent = await bot.send_video(
                    chat_id,
                    FSInputFile(file_path),
                    caption=caption,
                    reply_to_message_id=reply_to_message_id,
                )
                sent_file_id = sent.video.file_id if sent.video else None
            else:
                sent = await bot.send_document(
                    chat_id,
                    FSInputFile(file_path),
                    caption=caption,
                    reply_to_message_id=reply_to_message_id,
                )
                sent_file_id = sent.document.file_id if sent.document else None
            if sent_file_id:
                await cache_repository.save_cached_file(sticker_id, fmt, sent_file_id, redis=redis)
        except Exception as exc:
            logger.error("format_send_failed", output_format=fmt, error=str(exc))


async def convert_video_message(raw_path: str, workspace: str) -> tuple[bool, str]:
    output_path = os.path.join(workspace, "sticker.webm")
    success = await processor.convert_video_to_webm(raw_path, output_path)
    return success, output_path
