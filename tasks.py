import asyncio
import gc
import os
import shutil
import time

from aiogram import Bot
from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup
from celery.exceptions import SoftTimeLimitExceeded
from loguru import logger

import config
from celery_app import app
from utils import processor, texts
from utils.metrics import task_duration_seconds, tasks_total


def _build_reselect_keyboard(sticker_id: str, lang: str, sticker_type: str, set_name: str | None) -> InlineKeyboardMarkup:
    _emoji = {
        "zip":  "5778672437122045013",
        "tgs":  "5944777041709633960",
        "gif":  "5944777041709633960",
        "webp": "6030466823290360017",
        "mp4":  "5258077307985207053",
        "png":  "6030466823290360017",
    }
    def btn(label, fmt):
        return InlineKeyboardButton(text=label, callback_data=f"fmt:{fmt}:{sticker_id}", icon_custom_emoji_id=_emoji[fmt])

    if sticker_type == "static_webp":
        rows = [
            [btn("PNG", "png"), btn("WebP", "webp"), btn("ZIP", "zip")],
            [InlineKeyboardButton(text="ALL", callback_data=f"fmt:all:{sticker_id}", icon_custom_emoji_id="5348095454527635884")],
        ]
    else:
        row2 = [btn("WebP", "webp"), btn("PNG", "png")]
        if sticker_type == "tgs":
            row2.append(btn("TGS", "tgs"))
        rows = [
            [btn("ZIP", "zip"), btn("GIF", "gif"), btn("MP4", "mp4")],
            row2,
            [InlineKeyboardButton(text="ALL", callback_data=f"fmt:all:{sticker_id}", icon_custom_emoji_id="5348095454527635884")],
        ]
    if set_name:
        rows.append([InlineKeyboardButton(
            text=texts.get_text("pack_btn", lang),
            callback_data=f"pack_preview:{set_name}",
            icon_custom_emoji_id="5778672437122045013",
        )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _fmt_size(path: str) -> str:
    try:
        size = os.path.getsize(path)
        if size < 1024:
            return f"{size} B"
        if size < 1_048_576:
            return f"{size // 1024} KB"
        return f"{size / 1_048_576:.1f} MB"
    except Exception:
        return ""


@app.task(bind=True)
def process_sticker_task(self, chat_id, message_id, sticker_type, raw_path, formats_to_do, sticker_id, workspace, lang, set_name=None, show_reselect=True):
    t0 = time.monotonic()
    try:
        asyncio.run(
            _async_process_sticker(chat_id, message_id, sticker_type, raw_path, formats_to_do, sticker_id, workspace, lang, set_name, show_reselect)
        )
        tasks_total.labels(task_type="sticker", status="success").inc()
        task_duration_seconds.labels(task_type="sticker").observe(time.monotonic() - t0)
    except SoftTimeLimitExceeded:
        tasks_total.labels(task_type="sticker", status="timeout").inc()
        if os.path.exists(workspace):
            shutil.rmtree(workspace)
        raise
    except Exception:
        tasks_total.labels(task_type="sticker", status="error").inc()
        raise


async def _redis_cache(emoji_id: str, fmt: str, file_id: str) -> None:
    try:
        await config.redis_client.setex(
            f"cache:{emoji_id}:{fmt}", config.CACHE_TTL, file_id
        )
    except Exception as e:
        logger.warning("Redis cache write failed: {}", e)


async def _async_process_sticker(chat_id, message_id, sticker_type, raw_path, formats_to_do, sticker_id, workspace, lang, set_name=None, show_reselect=True):
    bot = Bot(token=config.BOT_TOKEN)

    async def update_progress(percent, current_format=None):
        bar = texts.get_progress_bar(percent)
        text = texts.get_text("processing", lang, progress_bar=bar, percent=percent)
        if current_format:
            text += f"\n{texts.get_text('converting', lang, format=current_format.upper())}"
        try:
            await bot.edit_message_text(text=text, chat_id=chat_id, message_id=message_id, parse_mode="HTML")
        except Exception:
            pass

    try:
        step_size = 70 / len(formats_to_do)
        current_p: float = 20.0

        for _i, f in enumerate(formats_to_do):
            current_p += step_size
            await update_progress(int(current_p), f)

            res_path = os.path.join(workspace, processor.get_branded_filename(sticker_id, f))

            if sticker_type == "tgs":
                if f == "tgs":
                    shutil.copy(raw_path, res_path)
                elif f == "zip":
                    json_path = os.path.join(workspace, processor.get_branded_filename(sticker_id, "json"))
                    await asyncio.get_running_loop().run_in_executor(None, processor.process_tgs, raw_path, json_path, res_path)
                elif f in ("gif", "webp"):
                    gif_path = os.path.join(workspace, processor.get_branded_filename(sticker_id, "gif"))
                    webp_path = os.path.join(workspace, processor.get_branded_filename(sticker_id, "webp"))
                    await asyncio.get_running_loop().run_in_executor(None, processor.export_to_raster, raw_path, gif_path, webp_path)
                elif f == "mp4":
                    await asyncio.get_running_loop().run_in_executor(None, processor.render_to_video, raw_path, res_path)
                elif f == "png":
                    await asyncio.get_running_loop().run_in_executor(None, processor.export_tgs_frame_png, raw_path, res_path)
            elif sticker_type == "webm":
                if f == "tgs":
                    continue
                elif f == "zip":
                    await asyncio.get_running_loop().run_in_executor(None, processor.process_webm_to_zip, raw_path, res_path)
                elif f in ("gif", "webp"):
                    gif_path = os.path.join(workspace, processor.get_branded_filename(sticker_id, "gif"))
                    webp_path = os.path.join(workspace, processor.get_branded_filename(sticker_id, "webp"))
                    await processor.process_webm_to_raster(raw_path, gif_path, webp_path)
                elif f == "mp4":
                    await processor.process_webm_to_video(raw_path, res_path)
                elif f == "png":
                    await asyncio.get_running_loop().run_in_executor(None, processor.export_webm_frame_png, raw_path, res_path)
            else:  # static_webp
                if f == "png":
                    await asyncio.get_running_loop().run_in_executor(None, processor.export_static_to_png, raw_path, res_path)
                elif f == "webp":
                    shutil.copy(raw_path, res_path)
                elif f == "zip":
                    await asyncio.get_running_loop().run_in_executor(None, processor.process_webm_to_zip, raw_path, res_path)
                else:
                    continue  # gif, mp4, tgs — static uchun qo'llanilmaydi

            gc.collect()

        await update_progress(90)

        # Send files with size caption and cache them
        for f in formats_to_do:
            if f == "tgs" and sticker_type != "tgs":
                continue
            file_path = os.path.join(workspace, processor.get_branded_filename(sticker_id, f))
            if not os.path.exists(file_path):
                continue

            size_str = _fmt_size(file_path)
            caption = f".{f.upper()} • {size_str}" if size_str else f".{f.upper()}"
            try:
                if f == "mp4":
                    sent = await bot.send_video(chat_id, FSInputFile(file_path), caption=caption)
                    sent_file_id = sent.video.file_id if sent.video else None
                else:
                    sent = await bot.send_document(chat_id, FSInputFile(file_path), caption=caption)
                    sent_file_id = sent.document.file_id if sent.document else None

                if sent_file_id:
                    await _redis_cache(sticker_id, f, sent_file_id)
            except Exception as e:
                logger.error("Send error for format {}: {}", f, e)

        await bot.edit_message_text(
            text=texts.get_text("done", lang),
            chat_id=chat_id,
            message_id=message_id,
            parse_mode="HTML",
        )

        if show_reselect:
            kb = _build_reselect_keyboard(sticker_id, lang, sticker_type, set_name)
            await bot.send_message(
                chat_id,
                texts.get_text("select_another", lang),
                reply_markup=kb,
                parse_mode="HTML",
            )

    except asyncio.TimeoutError:
        logger.error("Celery sticker task timeout")
        await bot.send_message(chat_id, texts.get_text("error_timeout", lang), parse_mode="HTML")
    except Exception as e:
        logger.error("Celery sticker task error: {}", e)
        err_str = str(e).lower()
        if "too large" in err_str or "file is too big" in err_str:
            msg = texts.get_text("error_too_large", lang)
        elif "unsupported" in err_str or "invalid" in err_str:
            msg = texts.get_text("error_unsupported", lang)
        else:
            msg = texts.get_text("error", lang, error=str(e)[:120])
        await bot.send_message(chat_id, msg, parse_mode="HTML")
    finally:
        if os.path.exists(workspace):
            shutil.rmtree(workspace)
        await bot.session.close()


@app.task(bind=True)
def process_video_to_webm_task(self, chat_id, message_id, raw_path, workspace, lang):
    t0 = time.monotonic()
    try:
        asyncio.run(
            _async_process_video(chat_id, message_id, raw_path, workspace, lang)
        )
        tasks_total.labels(task_type="video", status="success").inc()
        task_duration_seconds.labels(task_type="video").observe(time.monotonic() - t0)
    except SoftTimeLimitExceeded:
        tasks_total.labels(task_type="video", status="timeout").inc()
        if os.path.exists(workspace):
            shutil.rmtree(workspace)
        raise
    except Exception:
        tasks_total.labels(task_type="video", status="error").inc()
        raise


async def _async_process_video(chat_id, message_id, raw_path, workspace, lang):
    bot = Bot(token=config.BOT_TOKEN)

    async def update_progress(percent):
        bar = texts.get_progress_bar(percent)
        text = texts.get_text("processing_video", lang, progress_bar=bar, percent=percent)
        try:
            await bot.edit_message_text(text=text, chat_id=chat_id, message_id=message_id, parse_mode="HTML")
        except Exception:
            pass

    try:
        await update_progress(30)
        output_path = os.path.join(workspace, "sticker.webm")
        success = await processor.convert_video_to_webm(raw_path, output_path)

        if success and os.path.exists(output_path):
            await update_progress(90)
            size_str = _fmt_size(output_path)
            caption = f"{texts.get_text('video_done', lang)}\n💾 {size_str}" if size_str else texts.get_text("video_done", lang)
            await bot.send_document(
                chat_id,
                FSInputFile(output_path, filename="video_sticker.webm"),
                caption=caption,
                parse_mode="HTML",
            )
            await bot.edit_message_text(
                text=texts.get_text("done", lang),
                chat_id=chat_id,
                message_id=message_id,
                parse_mode="HTML",
            )
        else:
            await bot.send_message(chat_id, texts.get_text("video_error", lang), parse_mode="HTML")

    except Exception as e:
        logger.error("Celery video task error: {}", e)
        await bot.send_message(chat_id, texts.get_text("error", lang, error=str(e)[:120]), parse_mode="HTML")
    finally:
        if os.path.exists(workspace):
            shutil.rmtree(workspace)
        await bot.session.close()
