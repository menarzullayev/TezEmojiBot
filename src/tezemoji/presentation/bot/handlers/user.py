from __future__ import annotations

import asyncio
import json
import os
import random
import re
import uuid
import zipfile
from typing import cast

import structlog
from aiogram import Bot, F, Router, types
from aiogram.enums import ChatAction
from aiogram.filters import Command, or_f
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    Animation,
    CallbackQuery,
    Document,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    PhotoSize,
    Video,
)

from tezemoji.config import settings as config
from tezemoji.infrastructure.container import container
from tezemoji.infrastructure.db.repositories import (
    analytics_repository,
    cache_repository,
)
from tezemoji.infrastructure.idempotency import check_and_reserve, make_key
from tezemoji.infrastructure.observability.metrics import (
    ab_variant_shown,
    cache_ops_total,
    user_onboarding_total,
)
from tezemoji.infrastructure.resilience.throttling import init_user_throttle
from tezemoji.modules.premium.application.limits import (
    build_premium_keyboard,
    check_limit,
    increment_daily_usage,
)
from tezemoji.modules.processing.application.processing_service import resolve_output_formats
from tezemoji.modules.processing.infrastructure.processor import (
    clean_up_folder,
    create_workspace,
)
from tezemoji.modules.shared import manager, texts
from tezemoji.modules.users.application.commands.register_user import RegisterUserCommand
from tezemoji.modules.users.infrastructure import user_repository
from tezemoji.presentation.bot.states import Onboarding, ToStickerStates

logger = structlog.get_logger(__name__)

router = Router()


async def get_lang(user_id: int) -> str:
    return await user_repository.get_user_lang(user_id)


# ─── /start Command ─────────────────────────────────────────────────────────


@router.message(Command("start"))
async def cmd_start(message: types.Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not message.from_user:
        return

    result = await container.command_bus().dispatch(
        RegisterUserCommand(
            user_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
            raw_start_text=message.text,
            tg_lang=getattr(message.from_user, "language_code", None),
        )
    )
    is_new = result.is_new
    deep_link = result.deep_link

    view = await container.user_service().build_welcome_view(
        message.from_user.id,
        is_new,
        message.from_user.first_name,
        getattr(message.from_user, "language_code", None),
        deep_link=deep_link,
    )
    lang = view["lang"]
    logger.info(
        "start_command",
        user_id=message.from_user.id,
        username=message.from_user.username,
        lang=lang,
        is_new=is_new,
        deep_link=deep_link,
    )
    if is_new:
        user_onboarding_total.labels(step="start", lang="unknown").inc()
    lang_confirmed = await user_repository.get_lang_confirmed(message.from_user.id)
    if view["reply_markup"] is not None and not lang_confirmed:
        await state.set_state(Onboarding.pending_lang)
    else:
        await state.set_state(Onboarding.ready)

    await message.answer(view["text"], reply_markup=view.get("reply_markup"), parse_mode="HTML")


# ─── /lang Command ──────────────────────────────────────────────────────────


@router.message(Command("lang"))
async def cmd_lang(message: types.Message) -> None:
    if not message.from_user:
        return
    view = await container.user_service().build_language_selector_view(message.from_user.id)
    await message.answer(view["text"], reply_markup=view["reply_markup"], parse_mode="HTML")


@router.callback_query(F.data.startswith("onboard:"))
async def handle_onboard_lang(callback: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    """Step 2 of onboarding: lang selected → edit msg → short welcome + single CTA."""
    if not callback.data or not isinstance(callback.message, types.Message):
        return
    new_lang = callback.data.split(":")[1]
    uid = callback.from_user.id
    await user_repository.set_user_lang(uid, new_lang)
    await user_repository.set_lang_confirmed(uid)
    await callback.answer()
    # UX: "typing" delay — gives a premium, human-like feel
    await bot.send_chat_action(chat_id=callback.message.chat.id, action=ChatAction.TYPING)
    await asyncio.sleep(random.uniform(0.3, 0.5))
    # A/B test: deterministic variant selection per user
    welcome_text = texts.get_ab_text(
        "welcome_after_lang", uid, new_lang, name=callback.from_user.first_name
    )
    variant = texts.get_ab_variant(uid, experiment="welcome_after_lang")
    ab_variant_shown.labels(experiment="welcome_after_lang", variant=variant, lang=new_lang).inc()
    await callback.message.edit_text(
        welcome_text,
        parse_mode="HTML",
        reply_markup=container.user_service().ghost_keyboard(new_lang),
    )
    logger.info("onboarding_completed", user_id=uid, lang=new_lang, variant=variant)
    user_onboarding_total.labels(step="success", lang=new_lang).inc()
    await state.set_state(Onboarding.ready)
    # Early Rate Limiting: Initialize token bucket for the user
    await init_user_throttle(uid)


@router.message(Onboarding.pending_lang)
async def handle_pending_lang_lock(message: types.Message) -> None:
    """Lock interaction until language is selected."""
    try:
        await message.delete()
    except Exception:
        pass


@router.callback_query(F.data.startswith("ghost:"))
async def handle_ghost_btn(callback: CallbackQuery) -> None:
    """Secondary nav ghost buttons under the welcome message."""
    if not callback.data or not isinstance(callback.message, types.Message):
        return
    action = callback.data.split(":")[1]
    lang = await user_repository.get_user_lang(callback.from_user.id)
    await callback.answer()
    if action == "help":
        await callback.message.answer(texts.get_text("help", lang), parse_mode="HTML")
    elif action == "settings":
        view = await container.user_service().build_language_selector_view(callback.from_user.id)
        await callback.message.answer(
            view["text"], reply_markup=view["reply_markup"], parse_mode="HTML"
        )


@router.callback_query(F.data.startswith("setlang:"))
async def handle_set_lang(callback: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    if not callback.data or not isinstance(callback.message, types.Message):
        return
    new_lang = callback.data.split(":")[1]
    uid = callback.from_user.id
    await user_repository.set_user_lang(uid, new_lang)
    await user_repository.set_lang_confirmed(uid)
    await callback.answer(texts.strip_html(texts.get_text("lang_updated", new_lang)))

    # UX: "typing" delay — gives a premium, human-like feel
    await bot.send_chat_action(chat_id=callback.message.chat.id, action=ChatAction.TYPING)
    await asyncio.sleep(random.uniform(0.3, 0.5))

    # Sync: Use build_welcome_view to keep UI consistent with onboarding
    view = await container.user_service().build_welcome_view(
        uid, is_new=False, first_name=callback.from_user.first_name
    )
    await callback.message.edit_text(
        view["text"],
        reply_markup=container.user_service().ghost_keyboard(new_lang),
        parse_mode="HTML",
    )
    await state.set_state(Onboarding.ready)
    logger.info("language_changed", user_id=uid, lang=new_lang)


# ─── /help Command ──────────────────────────────────────────────────────────


@router.message(Command("help"))
async def cmd_help(message: types.Message) -> None:
    if not message.from_user:
        return
    lang = await get_lang(message.from_user.id)
    await message.answer(texts.get_text("help", lang), parse_mode="HTML")


# ─── /format — Default format ────────────────────────────────────────────────


@router.message(Command("format"))
async def cmd_format(message: types.Message) -> None:
    if not message.from_user:
        return
    view = await container.user_service().build_format_view(message.from_user.id)
    await message.answer(view["text"], reply_markup=view["reply_markup"], parse_mode="HTML")


@router.callback_query(F.data.startswith("set_fmt:"))
async def handle_set_format(callback: CallbackQuery) -> None:
    if not callback.data or not isinstance(callback.message, types.Message):
        return
    lang = await get_lang(callback.from_user.id)
    fmt = callback.data.split(":")[1]
    if fmt == "none":
        await user_repository.set_preferred_format(callback.from_user.id, None)
        await callback.answer(texts.strip_html(texts.get_text("format_cleared", lang)))
        await callback.message.edit_text(texts.get_text("format_cleared", lang), parse_mode="HTML")
    else:
        await user_repository.set_preferred_format(callback.from_user.id, fmt)
        await callback.answer(texts.strip_html(texts.get_text("format_set", lang, fmt=fmt.upper())))
        await callback.message.edit_text(
            texts.get_text("format_set", lang, fmt=fmt.upper()), parse_mode="HTML"
        )
    logger.info("default_format_set", user_id=callback.from_user.id, fmt=fmt)


# ─── /history Command ────────────────────────────────────────────────────────


@router.message(Command("history"))
async def cmd_history(message: types.Message) -> None:
    if not message.from_user:
        return
    view = await container.user_service().get_history_view(message.from_user.id, limit=10)
    await message.answer(view["text"], parse_mode="HTML")


# ─── /stats and /mystats Commands ────────────────────────────────────────────


@router.message(or_f(Command("stats"), Command("mystats")))
async def cmd_stats(message: types.Message) -> None:
    if not message.from_user:
        return
    view = await container.user_service().get_stats_view(message.from_user.id)
    await message.answer(view["text"], parse_mode="HTML")


# ─── /invite Command ─────────────────────────────────────────────────────────


@router.message(Command("invite"))
async def cmd_invite(message: types.Message) -> None:
    if not message.from_user:
        return
    view = await container.user_service().get_invite_view(message.from_user.id)
    await message.answer(view["text"], parse_mode="HTML")


# ─── Custom Emoji & Sticker Handlers ────────────────────────────────────────


@router.message(
    F.text
    & F.text.regexp(
        r"(?:https?://)?t\.me/(?:addstickers|addemoji)/([a-zA-Z0-9_]+)", flags=re.IGNORECASE
    )
)
async def handle_pack_link_msg(message: types.Message, bot: Bot) -> None:
    if not message.from_user or not message.text:
        return

    match = re.search(
        r"(?:https?://)?t\.me/(?:addstickers|addemoji)/([a-zA-Z0-9_]+)", message.text, re.IGNORECASE
    )
    if not match:
        return

    set_name = match.group(1)
    logger.info("pack_link_received", user_id=message.from_user.id, pack=set_name)

    lang = await get_lang(message.from_user.id)

    try:
        sticker_set = await bot.get_sticker_set(name=set_name)
        total = len(sticker_set.stickers)
        capped = min(total, config.MAX_PACK_EMOJIS)
        estimated_mb = round(capped * 0.015, 1)  # ~15KB per TGS (average actual size)

        text = texts.get_text(
            "pack_preview",
            lang,
            name=sticker_set.title,
            count=total,
            size=estimated_mb,
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=texts.get_text("pack_confirm", lang),
                        callback_data=f"pack:{set_name}",
                        icon_custom_emoji_id=config.EMOJI_TO_ID["✅"],
                    ),
                    InlineKeyboardButton(
                        text=texts.get_text("pack_cancel_btn", lang),
                        callback_data="pack_cancel",
                        icon_custom_emoji_id=config.EMOJI_TO_ID["❌"],
                    ),
                ]
            ]
        )
        await message.answer(text, reply_markup=kb, parse_mode="HTML")
    except Exception as e:
        logger.error("pack_link_preview_failed", error=str(e))
        await message.answer(texts.get_text("error", lang, error=str(e)), parse_mode="HTML")


@router.message(F.entities)
async def handle_custom_emoji_msg(message: types.Message, bot: Bot) -> None:
    if not message.from_user:
        return
    custom_emojis = [e for e in (message.entities or []) if e.type == "custom_emoji"]
    if not custom_emojis:
        return

    lang = await get_lang(message.from_user.id)
    await user_repository.upsert_user(
        message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
    )
    preferred_fmt = await user_repository.get_preferred_format(message.from_user.id)

    # Deduplicate emoji IDs (bir xabarda 🌐🌐 → faqat bitta)
    seen: set[str] = set()
    unique: list[str] = []
    for e in custom_emojis:
        if e.custom_emoji_id and e.custom_emoji_id not in seen:
            seen.add(e.custom_emoji_id)
            unique.append(e.custom_emoji_id)
    unique = unique[:5]  # max 5

    logger.info("custom_emoji_received", user_id=message.from_user.id, unique_count=len(unique))

    # Bir API chaqiruvida barcha stickerlarni olish
    sticker_list = await bot.get_custom_emoji_stickers(custom_emoji_ids=unique)
    if not sticker_list:
        return

    # ── Bitta emoji → oddiy format tanlash ──────────────────────────────────
    if len(sticker_list) == 1:
        sticker = sticker_list[0]
        emoji_id = unique[0]
        await analytics_repository.log_emoji_usage(emoji_id)
        set_name = getattr(sticker, "set_name", None)
        stype = "tgs" if sticker.is_animated else ("webm" if sticker.is_video else "static_webp")
        await show_format_selection(
            message,
            sticker,
            emoji_id,
            lang,
            sticker_type=stype,
            set_name=set_name,
            preferred_fmt=preferred_fmt,
        )
        return

    # ── Bir nechta emoji → batch mode ───────────────────────────────────────
    emojis_data = []
    for emoji_id, sticker in zip(unique, sticker_list, strict=False):
        await analytics_repository.log_emoji_usage(emoji_id)
        await user_repository.save_file_info(
            emoji_id, sticker.file_id, getattr(sticker, "set_name", None)
        )
        stype = "tgs" if sticker.is_animated else ("webm" if sticker.is_video else "static_webp")
        emojis_data.append(
            {
                "id": emoji_id,
                "file_id": sticker.file_id,
                "sticker_type": stype,
                "set_name": getattr(sticker, "set_name", None),
            }
        )

    batch_uuid = uuid.uuid4().hex  # 32 hex chars, callback safe (≤64 bytes)
    await config.redis_client.setex(
        f"batch:{batch_uuid}",
        3600,
        json.dumps({"emojis": emojis_data}),
    )

    kb = container.user_service().build_batch_keyboard(batch_uuid)
    prompt = texts.get_text("batch_select_format", lang, count=len(emojis_data))
    await message.reply(prompt, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data.startswith("bfmt:"))
async def handle_batch_format(callback: CallbackQuery) -> None:
    if not callback.data or not isinstance(callback.message, types.Message):
        return
    _, fmt, batch_uuid = callback.data.split(":", 2)
    lang = await get_lang(callback.from_user.id)

    allowed, used, limit = await check_limit(callback.from_user.id)
    if not allowed:
        await callback.answer(
            texts.strip_html(texts.get_text("limit_reached", lang, used=used, limit=limit)),
            show_alert=True,
        )
        await callback.message.answer(
            texts.get_text("upgrade_prompt", lang),
            reply_markup=build_premium_keyboard(lang),
            parse_mode="HTML",
        )
        return
    await increment_daily_usage(callback.from_user.id)

    raw = await config.redis_client.get(f"batch:{batch_uuid}")
    if not raw:
        await callback.answer(texts.get_text("batch_expired", lang), show_alert=True)
        return

    batch_data = json.loads(raw)
    emojis = batch_data["emojis"]

    # Lock check for batch (first emoji as representative or generic lock)
    # For batch, we lock the batch_uuid to avoid double clicks on the "ALL" button in batch mode.
    block_key = f"proc_lock:batch:{callback.from_user.id}:{batch_uuid}"
    if await config.redis_client.exists(block_key):
        await callback.answer(texts.get_text("processing_shared", lang), show_alert=True)
        return
    await config.redis_client.setex(block_key, 300, "locked")

    await callback.answer(texts.get_text("batch_queued", lang, count=len(emojis)))
    await config.redis_client.delete(f"batch:{batch_uuid}")

    # Keyboard'ni o'chirish — qayta bosilmasin
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

    quality = await _get_quality(callback.from_user.id)
    for emoji_info in emojis:
        sticker_id = emoji_info["id"]
        file_id = emoji_info["file_id"]
        set_name = emoji_info.get("set_name")
        stype = emoji_info.get("sticker_type", "tgs")

        status_msg = await callback.message.answer(
            texts.get_text("processing", lang, progress_bar=texts.get_progress_bar(10), percent=10),
            parse_mode="HTML",
        )

        try:
            formats_to_do = resolve_output_formats(stype, fmt)
            idem_key = make_key(callback.from_user.id, sticker_id, fmt)
            if not await check_and_reserve(config.redis_client, idem_key):
                await status_msg.edit_text(
                    texts.get_text("processing_shared", lang), parse_mode="HTML"
                )
                continue

            await container.task_queue().enqueue_sticker(
                callback.message.chat.id,
                status_msg.message_id,
                file_id,
                stype,
                formats_to_do,
                sticker_id,
                lang,
                set_name,
                False,
                quality,
                idem_key,
            )
        except Exception as e:
            logger.error("batch_emoji_failed", sticker_id=sticker_id, error=str(e))
            await status_msg.edit_text(
                texts.get_text("error", lang, error=str(e)[:100]), parse_mode="HTML"
            )


@router.message(F.sticker)
async def handle_sticker_msg(message: types.Message) -> None:
    if not message.from_user or not message.sticker:
        return
    sticker = message.sticker
    logger.info(
        "sticker_received",
        user_id=message.from_user.id,
        file_unique_id=sticker.file_unique_id,
    )

    lang, preferred_fmt, _ = await asyncio.gather(
        get_lang(message.from_user.id),
        user_repository.get_preferred_format(message.from_user.id),
        user_repository.upsert_user(
            message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        ),
    )
    await analytics_repository.log_emoji_usage(sticker.file_unique_id)

    if sticker.is_animated:
        stype = "tgs"
    elif sticker.is_video:
        stype = "webm"
    else:
        stype = "static_webp"

    await show_format_selection(
        message,
        sticker,
        sticker.file_unique_id,
        lang,
        sticker_type=stype,
        set_name=sticker.set_name,
        preferred_fmt=preferred_fmt,
    )


@router.message(or_f(F.video, F.animation, F.document.mime_type.startswith("video/")))
async def handle_video_msg(message: types.Message) -> None:
    if not message.from_user:
        return
    logger.info("video_received", user_id=message.from_user.id)
    lang = await get_lang(message.from_user.id)

    file_obj: Video | Animation | Document
    if message.video:
        file_obj = message.video
    elif message.animation:
        file_obj = message.animation
    elif message.document:
        file_obj = message.document
    else:
        return

    status_msg = await message.answer(
        texts.get_text(
            "processing_video", lang, progress_bar=texts.get_progress_bar(10), percent=10
        ),
        parse_mode="HTML",
    )

    try:
        await container.task_queue().enqueue_video(
            message.chat.id, status_msg.message_id, file_obj.file_id, lang
        )
    except Exception as e:
        logger.error("video_handler_failed", error=str(e))
        await status_msg.edit_text(texts.get_text("error", lang, error=str(e)), parse_mode="HTML")


# ─── /quality — Sifat tanlash ────────────────────────────────────────────────


@router.message(Command("quality"))
async def cmd_quality(message: types.Message) -> None:
    if not message.from_user:
        return
    lang = await get_lang(message.from_user.id)
    current = await _get_quality(message.from_user.id)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=texts.get_text("quality_low", lang), callback_data="quality:low"
                ),
                InlineKeyboardButton(
                    text=texts.get_text("quality_medium", lang), callback_data="quality:medium"
                ),
            ],
            [
                InlineKeyboardButton(
                    text=texts.get_text("quality_high", lang), callback_data="quality:high"
                ),
            ],
        ]
    )
    await message.answer(
        texts.get_text("select_quality", lang) + f"\n\n<b>Joriy:</b> {current}",
        reply_markup=kb,
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("quality:"))
async def handle_set_quality(callback: CallbackQuery) -> None:
    if not callback.data or not callback.from_user:
        return
    quality = callback.data.split(":", 1)[1]
    if quality not in ("low", "medium", "high"):
        await callback.answer()
        return
    lang = await get_lang(callback.from_user.id)
    await config.redis_client.set(f"quality:{callback.from_user.id}", quality, ex=86400 * 365)
    await callback.answer(
        texts.strip_html(texts.get_text("quality_set", lang, quality=quality.upper()))
    )
    if isinstance(callback.message, types.Message):
        await callback.message.edit_text(
            texts.get_text("quality_set", lang, quality=quality.upper()),
            parse_mode="HTML",
        )


async def _get_quality(user_id: int) -> str:
    try:
        val = await config.redis_client.get(f"quality:{user_id}")
        if isinstance(val, bytes):
            decoded = val.decode()
            if decoded in ("low", "medium", "high"):
                return decoded
        elif isinstance(val, str) and val in ("low", "medium", "high"):
            return val
    except Exception:
        pass
    return "medium"


# ─── /tosticker — Rasm → Stiker ──────────────────────────────────────────────


@router.message(Command("tosticker"))
async def cmd_tosticker(message: types.Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    lang = await get_lang(message.from_user.id)
    await state.set_state(ToStickerStates.waiting_image)
    await message.answer(texts.get_text("img_to_sticker_prompt", lang), parse_mode="HTML")


@router.message(ToStickerStates.waiting_image, Command("cancel"))
async def cmd_tosticker_cancel(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    lang = await get_lang(message.from_user.id) if message.from_user else "uz"
    await message.answer(texts.get_text("cancelled", lang), parse_mode="HTML")


@router.message(ToStickerStates.waiting_image, or_f(F.photo, F.document))
async def cmd_tosticker_receive(message: types.Message, bot: Bot, state: FSMContext) -> None:
    if not message.from_user:
        await state.clear()
        return
    await state.clear()
    lang = await get_lang(message.from_user.id)
    quality = await _get_quality(message.from_user.id)

    from tezemoji.modules.processing.infrastructure.processor import QUALITY_SIZES

    size = QUALITY_SIZES.get(quality, 512)

    workspace = create_workspace()
    try:
        file_obj: PhotoSize | Document
        if message.photo:
            file_obj = message.photo[-1]
        elif message.document:
            file_obj = message.document
        else:
            await message.answer(texts.get_text("img_to_sticker_error", lang), parse_mode="HTML")
            return

        status_msg = await message.answer(
            texts.get_text("processing", lang, progress_bar=texts.get_progress_bar(20), percent=20),
            parse_mode="HTML",
        )
        file_info = await bot.get_file(file_obj.file_id)
        raw_path = os.path.join(workspace, "raw_image")
        await bot.download_file(file_info.file_path or "", raw_path)

        from tezemoji.modules.processing.infrastructure.processor import (
            get_branded_filename,
            image_to_sticker,
        )

        out_path = os.path.join(workspace, get_branded_filename("sticker", "webp"))
        loop = asyncio.get_running_loop()
        ok = await loop.run_in_executor(None, image_to_sticker, raw_path, out_path, size)

        if ok and os.path.exists(out_path):
            caption = texts.get_text("img_to_sticker_done", lang)
            await bot.send_document(
                message.chat.id,
                FSInputFile(out_path, filename="sticker.webp"),
                caption=caption,
                parse_mode="HTML",
            )
            await status_msg.edit_text(texts.get_text("done", lang), parse_mode="HTML")
        else:
            await status_msg.edit_text(
                texts.get_text("img_to_sticker_error", lang), parse_mode="HTML"
            )
    except Exception as e:
        logger.error("to_sticker_failed", error=str(e))
        await message.answer(texts.get_text("error", lang, error=str(e)[:100]), parse_mode="HTML")
    finally:
        import shutil as _shutil

        if os.path.exists(workspace):
            _shutil.rmtree(workspace)


@router.message()
async def handle_any_msg(message: types.Message) -> None:
    if not message.from_user:
        return
    user_id = message.from_user.id
    content_type = message.content_type
    logger.debug("unknown_message", user_id=user_id, content_type=content_type)
    lang = await get_lang(user_id)
    if message.photo:
        await message.reply(texts.get_text("error_sent_photo", lang), parse_mode="HTML")
    elif message.text and not message.text.startswith("/"):
        await message.reply(texts.get_text("error_not_sticker", lang), parse_mode="HTML")
    elif content_type not in ("sticker", "text"):
        await message.reply(texts.get_text("error_sent_media", lang), parse_mode="HTML")


# ─── Format Selection Keyboard ───────────────────────────────────────────────


async def show_format_selection(
    message: types.Message,
    sticker: types.Sticker,
    sticker_id: str,
    lang: str,
    sticker_type: str = "tgs",
    set_name: str | None = None,
    preferred_fmt: str | None = None,
) -> None:
    await asyncio.gather(
        user_repository.save_file_info(
            sticker_id, sticker.file_id, getattr(sticker, "set_name", None)
        ),
        config.redis_client.setex(f"stype:{sticker_id}", 86400, sticker_type),
    )
    view = container.user_service().build_format_selection_view(
        lang, sticker_id, sticker_type, set_name, preferred_fmt
    )
    try:
        await message.reply(view["text"], reply_markup=view["reply_markup"], parse_mode="HTML")
    except Exception as e:
        logger.error(
            "format_selection_send_failed",
            error=str(e),
            reply_markup=view["reply_markup"],
        )
        raise


# ─── Format Selection Callback ──────────────────────────────────────────────


@router.callback_query(F.data.startswith("fmt:"))
async def handle_format_selection(callback: CallbackQuery, bot: Bot) -> None:
    if not callback.data or not isinstance(callback.message, types.Message):
        return
    _, fmt, sticker_id = callback.data.split(":", 2)
    lang = await get_lang(callback.from_user.id)

    # 1. Unified Locking (User + Sticker level)
    # Prevents concurrent "ALL" and individual format requests for the same sticker.
    lock_key = f"proc_lock:{callback.from_user.id}:{sticker_id}"
    if await config.redis_client.exists(lock_key):
        await callback.answer(texts.get_text("processing_shared", lang), show_alert=True)
        return

    allowed, used, limit = await check_limit(callback.from_user.id)
    if not allowed:
        await callback.answer(
            texts.strip_html(texts.get_text("limit_reached", lang, used=used, limit=limit)),
            show_alert=True,
        )
        await callback.message.answer(
            texts.get_text("upgrade_prompt", lang),
            reply_markup=build_premium_keyboard(lang),
            parse_mode="HTML",
        )
        return
    await increment_daily_usage(callback.from_user.id)

    file_id, set_name = await user_repository.get_file_info(sticker_id)

    if not file_id:
        logger.warning("missing_file_id_recovering", sticker_id=sticker_id)
        try:
            stickers = await bot.get_custom_emoji_stickers(custom_emoji_ids=[sticker_id])
            if stickers:
                file_id = stickers[0].file_id
                await user_repository.save_file_info(sticker_id, file_id)
            elif set_name:
                sticker_set = await bot.get_sticker_set(name=set_name)
                for s in sticker_set.stickers:
                    if s.file_unique_id == sticker_id:
                        file_id = s.file_id
                        await user_repository.save_file_info(sticker_id, file_id, set_name)
                        break
            if not file_id:
                await callback.answer(texts.get_text("error_file_lost", lang), show_alert=True)
                return
        except Exception as e:
            logger.error("file_id_recovery_failed", error=str(e))
            await callback.answer(texts.get_text("error_recovery", lang), show_alert=True)
            return

    # Cache check (single format)
    if fmt != "all":
        cached_id, cache_source = await cache_repository.get_cached_file(sticker_id, fmt)
        is_hit = cache_source in {"redis", "db"}
        cache_ops_total.labels(
            layer=cache_source or "miss", result="hit" if is_hit else "miss"
        ).inc()
        await cache_repository.log_cache_stat("hits" if is_hit else "misses")
        if cached_id:
            logger.info("cache_hit", output_format=fmt, sticker_id=sticker_id)
            try:
                if fmt == "mp4":
                    await callback.message.reply_video(cached_id, caption=f".{fmt.upper()}")
                else:
                    await callback.message.reply_document(cached_id, caption=f".{fmt.upper()}")
                await callback.answer(texts.get_text("done", lang))
                await user_repository.log_download(callback.from_user.id, sticker_id, fmt, 0)
                return
            except Exception as e:
                logger.warning(
                    "invalid_cache_clearing",
                    sticker_id=sticker_id,
                    output_format=fmt,
                    error=str(e),
                )
                await cache_repository.delete_cached_file(sticker_id, fmt)

    task = asyncio.create_task(
        process_selected_format(callback, fmt, file_id, sticker_id, lang, set_name)
    )
    manager.register_task(callback.from_user.id, task)
    await callback.answer()


@router.callback_query(F.data == "cancel_proc")
async def handle_cancel(callback: CallbackQuery) -> None:
    if not isinstance(callback.message, types.Message):
        return
    lang = await get_lang(callback.from_user.id)
    if manager.cancel_task(callback.from_user.id):
        await callback.message.edit_text(texts.get_text("cancelled", lang), parse_mode="HTML")
    else:
        await callback.answer()


# ─── Core Processing ─────────────────────────────────────────────────────────


async def process_selected_format(
    callback: CallbackQuery,
    fmt: str,
    file_id: str,
    sticker_id: str,
    lang: str,
    set_name: str | None = None,
) -> None:
    if not isinstance(callback.message, types.Message):
        logger.warning("callback_without_message", user_id=callback.from_user.id)
        return
    message = callback.message
    cancel_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=texts.get_text("cancel", lang),
                    callback_data="cancel_proc",
                    icon_custom_emoji_id=config.EMOJI_TO_ID.get("❌"),
                )
            ]
        ]
    )

    status_msg = cast(
        types.Message,
        await message.edit_text(
            texts.get_text("processing", lang, progress_bar=texts.get_progress_bar(10), percent=10),
            reply_markup=cancel_kb,
            parse_mode="HTML",
        ),
    )

    try:
        # 2. Set the unified lock before enqueuing
        lock_key = f"proc_lock:{callback.from_user.id}:{sticker_id}"
        is_locked = await config.redis_client.set(lock_key, "locked", ex=300, nx=True)
        if not is_locked:
            logger.info(
                "processing_already_in_progress",
                user_id=callback.from_user.id,
                sticker_id=sticker_id,
            )
            await status_msg.edit_text(texts.get_text("processing_shared", lang), parse_mode="HTML")
            return

        idem_key = make_key(callback.from_user.id, sticker_id, fmt)
        if not await check_and_reserve(config.redis_client, idem_key):
            await status_msg.edit_text(texts.get_text("processing_shared", lang), parse_mode="HTML")
            # Don't delete the lock_key here, let the other task finish it
            return

        stype_raw = await config.redis_client.get(f"stype:{sticker_id}")
        sticker_type = (stype_raw.decode() if isinstance(stype_raw, bytes) else stype_raw) or "tgs"
        formats_to_do = resolve_output_formats(sticker_type, fmt)
        quality = await _get_quality(callback.from_user.id)

        await container.task_queue().enqueue_sticker(
            message.chat.id,
            status_msg.message_id,
            file_id,
            sticker_type,
            formats_to_do,
            sticker_id,
            lang,
            set_name,
            True,
            quality,
            idem_key,
        )

    except Exception as e:
        logger.exception("selected_format_processing_failed")
        if isinstance(callback.message, types.Message):
            await callback.message.answer(
                texts.get_text("error", lang, error=str(e)), parse_mode="HTML"
            )
        else:
            logger.warning("error_reply_without_message", user_id=callback.from_user.id)
        manager.unregister_task(callback.from_user.id)


# ─── Pack Preview & Download ─────────────────────────────────────────────────


@router.callback_query(F.data.startswith("pack_preview:"))
async def handle_pack_preview(callback: CallbackQuery, bot: Bot) -> None:
    if not callback.data or not isinstance(callback.message, types.Message):
        return
    set_name = callback.data.split(":", 1)[1]
    lang = await get_lang(callback.from_user.id)
    await callback.answer()

    try:
        sticker_set = await bot.get_sticker_set(name=set_name)
        total = len(sticker_set.stickers)
        capped = min(total, config.MAX_PACK_EMOJIS)
        estimated_mb = round(capped * 0.015, 1)  # ~15KB per TGS (average actual size)

        text = texts.get_text(
            "pack_preview",
            lang,
            name=sticker_set.title,
            count=total,
            size=estimated_mb,
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=texts.get_text("pack_confirm", lang),
                        callback_data=f"pack:{set_name}",
                        icon_custom_emoji_id=config.EMOJI_TO_ID["✅"],
                    ),
                    InlineKeyboardButton(
                        text=texts.get_text("pack_cancel_btn", lang),
                        callback_data="pack_cancel",
                        icon_custom_emoji_id=config.EMOJI_TO_ID["❌"],
                    ),
                ]
            ]
        )
        await callback.message.answer(text, reply_markup=kb, parse_mode="HTML")
    except Exception as e:
        logger.error("pack_preview_failed", error=str(e))
        await callback.message.answer(
            texts.get_text("error", lang, error=str(e)), parse_mode="HTML"
        )


@router.callback_query(F.data == "pack_cancel")
async def handle_pack_cancel(callback: CallbackQuery) -> None:
    if isinstance(callback.message, types.Message):
        await callback.message.delete()
    await callback.answer()


@router.callback_query(F.data.startswith("pack:"))
async def handle_pack_download(callback: CallbackQuery, bot: Bot) -> None:
    if not callback.data or not isinstance(callback.message, types.Message):
        return
    set_name = callback.data.split(":")[1]
    lang = await get_lang(callback.from_user.id)
    await callback.answer()

    sticker_set = await bot.get_sticker_set(name=set_name)
    total = min(len(sticker_set.stickers), config.MAX_PACK_EMOJIS)
    status_msg = await callback.message.answer(
        texts.get_text("pack_loading", lang, current=0, total=total), parse_mode="HTML"
    )

    workspace = create_workspace()
    zip_path = os.path.join(workspace, f"{set_name}_full_pack.zip")

    try:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            for i, sticker in enumerate(sticker_set.stickers[: config.MAX_PACK_EMOJIS]):
                st_p = os.path.join(workspace, f"{sticker.file_unique_id}.tgs")
                file = await bot.get_file(sticker.file_id)
                await bot.download_file(file.file_path or "", st_p)
                zipf.write(st_p, f"{sticker.file_unique_id}.tgs")

                if i % 10 == 0 and i > 0:
                    try:
                        await status_msg.edit_text(
                            texts.get_text("pack_loading", lang, current=i, total=total),
                            parse_mode="HTML",
                        )
                    except Exception:
                        pass

        size_str = ""
        try:
            size_bytes = os.path.getsize(zip_path)
            size_str = f" • {size_bytes / 1_048_576:.1f} MB"
        except Exception:
            pass

        await callback.message.reply_document(
            FSInputFile(zip_path),
            caption=f"📦 {sticker_set.title}{size_str}",
        )
        await user_repository.log_download(callback.from_user.id, set_name, "zip", 0)
    except Exception as e:
        await callback.message.answer(
            texts.get_text("error", lang, error=str(e)), parse_mode="HTML"
        )
    finally:
        clean_up_folder(workspace)
        try:
            await status_msg.delete()
        except Exception:
            pass


@router.message(F.text, Onboarding.ready)
async def handle_text_fallback(message: types.Message) -> None:
    """Contextual error handling: user sent text instead of a sticker/emoji in ready state."""
    if not message.text or not message.from_user:
        return
    if message.text.startswith("/"):
        return
    lang = await get_lang(message.from_user.id)
    await message.reply(texts.get_text("error_not_sticker", lang), parse_mode="HTML")


# ─── Inline Mode ────────────────────────────────────────────────────────────


@router.inline_query()
async def handle_inline_query(inline_query: InlineQuery) -> None:
    bot_username = config.BOT_USERNAME.lstrip("@")
    results = [
        InlineQueryResultArticle(
            id="info",
            title="TezEmojiBot — Premium Emoji Downloader",
            description="ZIP · TGS · GIF · WebP · MP4 — barcha formatlar!",
            thumbnail_url="https://telegram.org/img/t_logo.png",
            input_message_content=InputTextMessageContent(
                message_text=(
                    f"<b>TezEmojiBot</b> — Premium emoji va stikerlarni barcha formatlarda yuklab oling!\n\n"
                    f"• ZIP, TGS, GIF, WebP, MP4\n"
                    f"• Butun stiker packni yuklab olish\n\n"
                    f"👉 @{bot_username}"
                ),
                parse_mode="HTML",
            ),
        )
    ]
    await inline_query.answer(results, cache_time=3600)  # type: ignore[arg-type]
