import asyncio
import os
import shutil
import time
from datetime import datetime, timezone

from aiogram import Bot
from aiogram.types import FSInputFile
from celery.exceptions import SoftTimeLimitExceeded
from loguru import logger
from opentelemetry import trace

from tezemoji.config import settings as config
from tezemoji.domain.events import StickerConverted
from tezemoji.infrastructure.events import get_event_bus
from tezemoji.infrastructure.idempotency import mark_done
from tezemoji.infrastructure.observability.metrics import (
    task_duration_seconds,
    tasks_total,
)
from tezemoji.infrastructure.queue.celery_app import app
from tezemoji.modules.processing.application import processing_service
from tezemoji.modules.shared import texts


@app.task(bind=True)
def process_sticker_task(self, chat_id, message_id, sticker_type, raw_path, formats_to_do, sticker_id, workspace, lang, set_name=None, show_reselect=True, quality="medium", idem_key: str | None = None):
    tracer = trace.get_tracer(__name__)
    t0 = time.monotonic()
    try:
        with tracer.start_as_current_span("process_sticker", attributes={
            "chat_id": str(chat_id),
            "sticker_id": str(sticker_id),
            "sticker_type": sticker_type,
            "formats_count": len(formats_to_do) if formats_to_do else 0,
            "quality": quality,
        }):
            asyncio.run(
                _async_process_sticker(chat_id, message_id, sticker_type, raw_path, formats_to_do, sticker_id, workspace, lang, set_name, show_reselect, quality, idem_key)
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


async def _publish_sticker_converted(user_id: int, sticker_id: str, fmt: str, quality: str) -> None:
    """Publish StickerConverted domain event — EDA entry point."""
    try:
        event = StickerConverted(
            user_id=user_id,
            emoji_id=sticker_id,
            format=fmt,
            quality=quality,
        )
        await get_event_bus().publish(event)
    except Exception as exc:
        logger.warning("StickerConverted event publish failed: {}", exc)


async def _redis_cache(emoji_id: str, fmt: str, file_id: str) -> None:
    try:
        await config.redis_client.setex(f"cache:{emoji_id}:{fmt}", config.CACHE_TTL, file_id)
    except Exception as e:
        logger.warning("Redis cache write failed: {}", e)


async def _async_process_sticker(chat_id, message_id, sticker_type, raw_path, formats_to_do, sticker_id, workspace, lang, set_name=None, show_reselect=True, quality="medium", idem_key: str | None = None):
    from tezemoji.infrastructure.db.core import close_db, init_db
    await init_db()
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
        await processing_service.convert_sticker_formats(
            sticker_type,
            raw_path,
            workspace,
            sticker_id,
            formats_to_do,
            update_progress,
            quality=quality,
        )

        await update_progress(90)
        await processing_service.send_processed_files(
            bot,
            chat_id,
            sticker_id,
            workspace,
            formats_to_do,
            sticker_type,
        )

        await bot.edit_message_text(
            text=texts.get_text("done", lang),
            chat_id=chat_id,
            message_id=message_id,
            parse_mode="HTML",
        )

        fmt_label = formats_to_do[0] if len(formats_to_do) == 1 else "multi"
        await _publish_sticker_converted(chat_id, sticker_id, fmt_label, quality)

        if idem_key:
            await mark_done(config.redis_client, idem_key)

        if show_reselect:
            kb = processing_service.build_reselect_keyboard(sticker_id, lang, sticker_type, set_name)
            await bot.send_message(
                chat_id,
                texts.get_text("select_another", lang),
                reply_markup=kb,
                parse_mode="HTML",
            )

    except TimeoutError:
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
        try:
            for f in formats_to_do:
                await config.redis_client.delete(f"proc_lock:{sticker_id}:{f}")
            await config.redis_client.delete(f"proc_lock:{sticker_id}:all")
        except Exception as e:
            logger.warning("Failed to release locks: {}", e)
        await bot.session.close()
        await close_db()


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


# ─── Scheduled Broadcast Dispatcher ─────────────────────────────────────────

@app.task
def dispatch_scheduled_broadcasts_task():
    asyncio.run(_async_dispatch_broadcasts())


async def _async_dispatch_broadcasts() -> None:
    from tezemoji.infrastructure.db.core import close_db, init_db
    from tezemoji.infrastructure.db.repositories import broadcast_repository, user_repository
    from tezemoji.modules.admin.application.admin_service import execute_broadcast

    await init_db()
    bot = Bot(token=config.BOT_TOKEN)
    try:
        now = datetime.now(timezone.utc).replace(tzinfo=None)  # DB stores naive UTC
        pending = await broadcast_repository.get_pending_broadcasts(now)
        for bc in pending:
            await broadcast_repository.mark_broadcast_running(bc["id"])
            try:
                user_ids = await user_repository.get_all_active_user_ids()
                result = await execute_broadcast(bot, bc["payload"], user_ids)
                await broadcast_repository.mark_broadcast_done(bc["id"], result["success"], result["failed"])
                logger.info("Dispatch broadcast #{}: sent={}, failed={}", bc["id"], result["success"], result["failed"])
            except Exception as e:
                logger.error("Dispatch broadcast #{} failed: {}", bc["id"], e)
                await broadcast_repository.mark_broadcast_failed(bc["id"])
    finally:
        await bot.session.close()
        await close_db()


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
        success, output_path = await processing_service.convert_video_message(raw_path, workspace)

        if success and os.path.exists(output_path):
            await update_progress(90)
            size_str = processing_service.format_size(output_path)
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

