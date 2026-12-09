from __future__ import annotations

import asyncio
import json
import os
import shutil
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, Protocol, cast

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter
from aiogram.types import FSInputFile
from celery.exceptions import SoftTimeLimitExceeded
from redis.asyncio import Redis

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
from tezemoji.runtime.worker_runtime import run_async_task

logger = structlog.get_logger(__name__)


class CeleryTask(Protocol):
    """The Celery task methods this module uses (the decorator itself is untyped)."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...
    def delay(self, *args: Any, **kwargs: Any) -> Any: ...
    def run(self, *args: Any, **kwargs: Any) -> Any: ...


celery_task: Callable[..., Callable[[Callable[..., Any]], CeleryTask]] = cast(Any, app.task)


@celery_task(bind=True)
def process_sticker_task(
    self: Any,
    chat_id: int,
    message_id: int,
    file_id: str,
    sticker_type: str,
    formats_to_do: list[str],
    sticker_id: str,
    lang: str,
    set_name: str | None = None,
    show_reselect: bool = True,
    quality: str = "medium",
    idem_key: str | None = None,
) -> None:
    t0 = time.monotonic()
    workspace = None
    try:
        run_async_task(
            _async_process_sticker,
            chat_id,
            message_id,
            file_id,
            sticker_type,
            formats_to_do,
            sticker_id,
            lang,
            set_name,
            show_reselect,
            quality,
            idem_key,
        )
        tasks_total.labels(task_type="sticker", status="success").inc()
        task_duration_seconds.labels(task_type="sticker").observe(time.monotonic() - t0)
    except SoftTimeLimitExceeded:
        tasks_total.labels(task_type="sticker", status="timeout").inc()
        if workspace and os.path.exists(workspace):
            shutil.rmtree(workspace)
        raise
    except Exception:
        tasks_total.labels(task_type="sticker", status="error").inc()
        raise


async def _edit_or_send(bot: Bot, chat_id: int, message_id: int | None, text: str) -> None:
    """Edit processing message to show error/result, falling back to a new message."""
    if message_id:
        try:
            await bot.edit_message_text(
                text=text,
                chat_id=chat_id,
                message_id=message_id,
                reply_markup=None,
                parse_mode="HTML",
            )
            return
        except Exception:
            pass
    await bot.send_message(chat_id, text, parse_mode="HTML")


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
        logger.warning("sticker_converted_publish_failed", error=str(exc))


async def _redis_cache(emoji_id: str, fmt: str, file_id: str) -> None:
    try:
        await config.redis_client.setex(f"cache:{emoji_id}:{fmt}", config.CACHE_TTL, file_id)
    except Exception as e:
        logger.warning("redis_cache_write_failed", error=str(e))


async def _async_process_sticker(
    redis: Redis,
    chat_id: int,
    message_id: int,
    file_id: str,
    sticker_type: str,
    formats_to_do: list[str],
    sticker_id: str,
    lang: str,
    set_name: str | None = None,
    show_reselect: bool = True,
    quality: str = "medium",
    idem_key: str | None = None,
) -> None:
    from tezemoji.infrastructure.db.repositories import cache_repository
    from tezemoji.modules.processing.infrastructure.processor import (
        create_workspace,
        detect_sticker_type,
    )

    bot = Bot(token=config.BOT_TOKEN)
    workspace = create_workspace()
    raw_path = os.path.join(workspace, "raw_input.tgs")

    last_update_time = 0.0

    async def update_progress(percent: int, current_format: str | None = None) -> None:
        nonlocal last_update_time
        now = time.monotonic()
        # Max 1 edit per 1.5s to avoid Telegram 429
        if now - last_update_time < 1.5 and percent < 100:
            return

        last_update_time = now
        bar = texts.get_progress_bar(percent)
        text = texts.get_text("processing", lang, progress_bar=bar, percent=percent)
        if current_format:
            text += f"\n{texts.get_text('converting', lang, format=current_format.upper())}"
        try:
            await bot.edit_message_text(
                text=text, chat_id=chat_id, message_id=message_id, parse_mode="HTML"
            )
        except Exception:
            pass

    try:
        await update_progress(10)
        tg_file = await bot.get_file(file_id)
        await bot.download_file(tg_file.file_path or "", raw_path)
        sticker_type = detect_sticker_type(raw_path) or sticker_type

        # ─── Smart Caching & Redundancy Check ───────────────────────────────
        to_convert = []
        for f in formats_to_do:
            # 1. Skip if input == output (Redundancy Check)
            if f == sticker_type and f in ("tgs", "webm"):
                logger.info("redundancy_hit", sticker_id=sticker_id, output_format=f)
                try:
                    cap = f".{f.upper()}\n📥 @{config.BOT_USERNAME.lstrip('@')}"
                    if f == "mp4":  # webm might be video
                        await bot.send_video(
                            chat_id, file_id, caption=cap, reply_to_message_id=message_id
                        )
                    else:
                        await bot.send_document(
                            chat_id, file_id, caption=cap, reply_to_message_id=message_id
                        )
                    # Cache the original file_id for this format too
                    await cache_repository.save_cached_file(sticker_id, f, file_id, redis=redis)
                    continue
                except Exception as e:
                    logger.warning("original_file_send_failed", output_format=f, error=str(e))

            # 2. Skip if cached (Smart Caching)
            cached_id, _ = await cache_repository.get_cached_file(sticker_id, f, redis=redis)
            if cached_id:
                logger.info("worker_cache_hit", output_format=f, sticker_id=sticker_id)
                try:
                    cap = f".{f.upper()}\n📥 @{config.BOT_USERNAME.lstrip('@')}"
                    if f == "mp4":
                        await bot.send_video(
                            chat_id, cached_id, caption=cap, reply_to_message_id=message_id
                        )
                    else:
                        await bot.send_document(
                            chat_id, cached_id, caption=cap, reply_to_message_id=message_id
                        )
                    continue  # Skip to_convert list
                except Exception as e:
                    logger.warning(
                        "cached_file_send_failed_reconverting",
                        output_format=f,
                        error=str(e),
                    )

            to_convert.append(f)

        # ─── Conversion ─────────────────────────────────────────────────────
        if to_convert:
            await update_progress(20)
            await processing_service.convert_sticker_formats(
                sticker_type,
                raw_path,
                workspace,
                sticker_id,
                to_convert,
                update_progress,
                quality=quality,
            )

            await update_progress(90)
            await processing_service.send_processed_files(
                bot,
                chat_id,
                sticker_id,
                workspace,
                to_convert,
                sticker_type,
                redis=redis,
                reply_to_message_id=message_id,
            )

        # ─── Finalize ───────────────────────────────────────────────────────
        await bot.edit_message_text(
            text=texts.get_text("done", lang),
            chat_id=chat_id,
            message_id=message_id,
            reply_markup=None,
            parse_mode="HTML",
        )

        fmt_label = formats_to_do[0] if len(formats_to_do) == 1 else "multi"
        await _publish_sticker_converted(chat_id, sticker_id, fmt_label, quality)

        if idem_key:
            await mark_done(redis, idem_key)

        if show_reselect:
            kb = processing_service.build_reselect_keyboard(
                sticker_id, lang, sticker_type, set_name
            )
            await bot.send_message(
                chat_id,
                texts.get_text("select_another", lang),
                reply_markup=kb,
                parse_mode="HTML",
            )

    except TimeoutError:
        logger.error("sticker_task_timeout")
        await _edit_or_send(bot, chat_id, message_id, texts.get_text("error_timeout", lang))
    except Exception as e:
        logger.exception("sticker_task_failed")
        err_str = str(e).lower()
        msg = texts.get_text("error", lang, error=str(e)[:120])
        if "too large" in err_str:
            msg = texts.get_text("error_too_large", lang)
        elif "unsupported" in err_str:
            msg = texts.get_text("error_unsupported", lang)
        await _edit_or_send(bot, chat_id, message_id, msg)
    finally:
        if os.path.exists(workspace):
            shutil.rmtree(workspace)
        try:
            # Release unified lock
            await redis.delete(f"proc_lock:{chat_id}:{sticker_id}")
        except Exception as e:
            logger.warning("lock_release_failed", error=str(e))
        await bot.session.close()


@celery_task(bind=True)
def process_video_to_webm_task(
    self: Any, chat_id: int, message_id: int, file_id: str, lang: str
) -> None:
    t0 = time.monotonic()
    try:
        run_async_task(_async_process_video, chat_id, message_id, file_id, lang)
        tasks_total.labels(task_type="video", status="success").inc()
        task_duration_seconds.labels(task_type="video").observe(time.monotonic() - t0)
    except SoftTimeLimitExceeded:
        tasks_total.labels(task_type="video", status="timeout").inc()
        raise
    except Exception:
        tasks_total.labels(task_type="video", status="error").inc()
        raise


# ─── Scheduled Broadcast Dispatcher ─────────────────────────────────────────


@celery_task()
def dispatch_scheduled_broadcasts_task() -> None:
    run_async_task(_async_dispatch_broadcasts)


async def _async_dispatch_broadcasts(redis: Redis) -> None:
    from tezemoji.infrastructure.container import container
    from tezemoji.infrastructure.db.repositories import broadcast_repository
    from tezemoji.modules.users.infrastructure import user_repository

    bot = Bot(token=config.BOT_TOKEN)
    try:
        now = datetime.now(UTC).replace(tzinfo=None)  # DB stores naive UTC
        pending = await broadcast_repository.get_pending_broadcasts(now)
        for bc in pending:
            await broadcast_repository.mark_broadcast_running(bc["id"])
            try:
                user_ids = await user_repository.get_all_active_user_ids()
                result = await container.admin_service().execute_broadcast(
                    bot, bc["payload"], user_ids
                )
                await broadcast_repository.mark_broadcast_done(
                    bc["id"], result["success"], result["failed"]
                )
                logger.info(
                    "broadcast_dispatched",
                    broadcast_id=bc["id"],
                    success=result["success"],
                    failed=result["failed"],
                )
            except Exception as e:
                logger.error("broadcast_dispatch_failed", broadcast_id=bc["id"], error=str(e))
                await broadcast_repository.mark_broadcast_failed(bc["id"])
    finally:
        await bot.session.close()


async def _async_process_video(
    redis: Redis, chat_id: int, message_id: int, file_id: str, lang: str
) -> None:
    from tezemoji.modules.processing.infrastructure.processor import create_workspace

    bot = Bot(token=config.BOT_TOKEN)
    workspace = create_workspace()
    raw_path = os.path.join(workspace, "raw_video")

    async def update_progress(percent: int) -> None:
        bar = texts.get_progress_bar(percent)
        text = texts.get_text("processing_video", lang, progress_bar=bar, percent=percent)
        try:
            await bot.edit_message_text(
                text=text, chat_id=chat_id, message_id=message_id, parse_mode="HTML"
            )
        except Exception:
            pass

    try:
        await update_progress(15)
        tg_file = await bot.get_file(file_id)
        await bot.download_file(tg_file.file_path or "", raw_path)

        await update_progress(30)
        success, output_path = await processing_service.convert_video_message(raw_path, workspace)

        if success and os.path.exists(output_path):
            await update_progress(90)
            size_str = processing_service.format_size(output_path)
            caption_parts = [texts.get_text("video_done", lang)]
            if size_str:
                caption_parts.append(f"💾 {size_str}")
            caption_parts.append(f"📥 @{config.BOT_USERNAME.lstrip('@')}")
            await bot.send_document(
                chat_id,
                FSInputFile(output_path, filename="video_sticker.webm"),
                caption="\n".join(caption_parts),
                parse_mode="HTML",
            )
            await bot.edit_message_text(
                text=texts.get_text("done", lang),
                chat_id=chat_id,
                message_id=message_id,
                reply_markup=None,
                parse_mode="HTML",
            )
        else:
            await _edit_or_send(bot, chat_id, message_id, texts.get_text("video_error", lang))

    except Exception as e:
        logger.error("video_task_failed", error=str(e))
        await _edit_or_send(
            bot, chat_id, message_id, texts.get_text("error", lang, error=str(e)[:120])
        )
    finally:
        if os.path.exists(workspace):
            shutil.rmtree(workspace)
        await bot.session.close()


@celery_task(bind=True)
def execute_segmented_broadcast_task(
    self: Any,
    payloads_by_lang: dict[str, dict[str, Any]],
    grouped_users: dict[str, list[int]],
    admin_id: int,
) -> None:
    """Entry point for the segmented broadcast task."""
    run_async_task(
        _async_segmented_broadcast, payloads_by_lang, grouped_users, admin_id, self.request.id
    )


async def _is_reached(redis: Redis, sent_key: str, uid: int) -> bool:
    """Per-recipient delivery mark (see _async_segmented_broadcast)."""
    return bool(await cast(Awaitable[bool], redis.sismember(sent_key, str(uid))))


async def _mark_reached(redis: Redis, sent_key: str, uid: int) -> None:
    await cast(Awaitable[int], redis.sadd(sent_key, str(uid)))
    await cast(Awaitable[bool], redis.expire(sent_key, 86400))


async def _async_segmented_broadcast(
    redis: Redis,
    payloads_by_lang: dict[str, dict[str, Any]],
    grouped_users: dict[str, list[int]],
    admin_id: int,
    task_id: str,
) -> None:
    from tezemoji.infrastructure.container import container

    bot = Bot(token=config.BOT_TOKEN)

    total_users = sum(len(uids) for uids in grouped_users.values())
    processed_count = 0
    success_count = 0
    failed_count = 0

    processed_payloads = container.admin_service().pre_process_broadcast_payloads(payloads_by_lang)
    fallback_lang = "uz"

    progress_key = f"broadcast_progress:{task_id}"
    # Per-recipient delivery marks: a re-run of this job (redelivered after a crash) skips
    # users already reached, so they do not get the message twice.
    sent_key = f"broadcast_sent:{task_id}"

    try:
        for lang, user_ids in grouped_users.items():
            # Match lang, fallback to 'uz', or pick first available
            p = (
                processed_payloads.get(lang)
                or processed_payloads.get(fallback_lang)
                or next(iter(processed_payloads.values()), None)
            )
            if not p:
                continue

            btype = p["type"]
            text = p["text"]
            file_id = p["file_id"]
            entities = p["entities"]
            kb = p["kb"]

            for uid in user_ids:
                if await _is_reached(redis, sent_key, uid):
                    # Reached by an earlier run of this job: count it, do not send again.
                    success_count += 1
                    processed_count += 1
                    continue
                delivered = False
                try:
                    if btype == "text":
                        await bot.send_message(uid, text, entities=entities, reply_markup=kb)
                    elif btype == "photo":
                        await bot.send_photo(
                            uid,
                            file_id,
                            caption=text or None,
                            caption_entities=entities or None,
                            reply_markup=kb,
                        )
                    elif btype == "video":
                        await bot.send_video(
                            uid,
                            file_id,
                            caption=text or None,
                            caption_entities=entities or None,
                            reply_markup=kb,
                        )
                    success_count += 1
                    delivered = True
                except TelegramRetryAfter as e:
                    await asyncio.sleep(e.retry_after)
                    # Retry once
                    try:
                        if btype == "text":
                            await bot.send_message(uid, text, entities=entities, reply_markup=kb)
                        elif btype == "photo":
                            await bot.send_photo(
                                uid,
                                file_id,
                                caption=text or None,
                                caption_entities=entities or None,
                                reply_markup=kb,
                            )
                        elif btype == "video":
                            await bot.send_video(
                                uid,
                                file_id,
                                caption=text or None,
                                caption_entities=entities or None,
                                reply_markup=kb,
                            )
                        success_count += 1
                        delivered = True
                    except Exception:
                        failed_count += 1
                except Exception:
                    failed_count += 1

                if delivered:
                    await _mark_reached(redis, sent_key, uid)
                processed_count += 1

                # Throttling to respect Telegram limits (max 30 msgs/sec)
                # 0.035s delay ≈ 28 msgs/sec
                await asyncio.sleep(0.035)

                # Update progress in Redis every 20 messages or at the end
                if processed_count % 20 == 0 or processed_count == total_users:
                    progress = {
                        "processed": processed_count,
                        "success": success_count,
                        "failed": failed_count,
                        "total": total_users,
                        "percent": int((processed_count / total_users) * 100)
                        if total_users > 0
                        else 100,
                        "status": "running" if processed_count < total_users else "done",
                    }
                    await redis.setex(progress_key, 3600, json.dumps(progress))

        # Final update
        final_progress = {
            "processed": total_users,
            "success": success_count,
            "failed": failed_count,
            "total": total_users,
            "percent": 100,
            "status": "done",
        }
        await redis.setex(progress_key, 3600, json.dumps(final_progress))

    except Exception as e:
        logger.error("segmented_broadcast_failed", task_id=task_id, error=str(e))
        await redis.setex(progress_key, 3600, json.dumps({"status": "failed", "error": str(e)}))
    finally:
        await bot.session.close()
