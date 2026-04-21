import asyncio
import json
import os
import re
import uuid
import zipfile

from aiogram import Bot, F, Router, types
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
)
from loguru import logger

import config
import db.database as db
import utils.manager as manager
import utils.texts as texts
from tezemoji.modules.processing.application.processing_service import resolve_output_formats
from tezemoji.modules.users.application import user_service
from utils.limits import (
    DAILY_FREE_LIMIT,
    build_premium_keyboard,
    check_limit,
    increment_daily_usage,
)
from utils.processor import (
    clean_up_folder,
    create_workspace,
    detect_sticker_type,
)

router = Router()

# ─── Helpers ────────────────────────────────────────────────────────────────

async def get_lang(user_id):
    return await db.get_user_lang(user_id)

def get_msg_file_id(msg: types.Message) -> str | None:
    if msg.document:
        return msg.document.file_id
    if msg.animation:
        return msg.animation.file_id
    if msg.video:
        return msg.video.file_id
    return None

def _build_format_keyboard(sticker_id: str, lang: str, sticker_type: str, set_name: str | None, preferred_fmt: str | None) -> InlineKeyboardMarkup:
    """Build the format selection keyboard."""
    def btn(text, fmt):
        _icons = {
            "zip":  "5778672437122045013",
            "tgs":  "5944777041709633960",
            "gif":  "5944777041709633960",
            "webp": "6030466823290360017",
            "mp4":  "5258077307985207053",
            "png":  "6030466823290360017",
        }
        label = f"★ {text}" if preferred_fmt == fmt else text
        return InlineKeyboardButton(text=label, callback_data=f"fmt:{fmt}:{sticker_id}", icon_custom_emoji_id=_icons.get(fmt, ""))

    all_btn = InlineKeyboardButton(
        text="★ ALL" if preferred_fmt else "ALL",
        callback_data=f"fmt:all:{sticker_id}",
        icon_custom_emoji_id="5348095454527635884",
    )

    if sticker_type == "static_webp":
        rows = [
            [btn("PNG", "png"), btn("WebP", "webp"), btn("ZIP", "zip")],
            [all_btn],
        ]
    else:
        row2 = [btn("WebP", "webp"), btn("PNG", "png")]
        if sticker_type == "tgs":
            row2.append(btn("TGS", "tgs"))
        rows = [
            [btn("ZIP", "zip"), btn("GIF", "gif"), btn("MP4", "mp4")],
            row2,
            [all_btn],
        ]

    if set_name:
        rows.append([InlineKeyboardButton(
            text=texts.get_text("pack_btn", lang),
            callback_data=f"pack_preview:{set_name}",
            icon_custom_emoji_id="5778672437122045013",
        )])

    return InlineKeyboardMarkup(inline_keyboard=rows)


# ─── /start Command ─────────────────────────────────────────────────────────

@router.message(Command("start"))
async def cmd_start(message: types.Message, bot: Bot):
    if not message.from_user:
        return

    is_new = await user_service.register_user_and_handle_referral(
        message.from_user,
        message.text,
        bot,
    )

    lang = await get_lang(message.from_user.id)
    logger.info("👤 /start: user_id={}, username={}, lang={}, is_new={}",
                message.from_user.id, message.from_user.username, lang, is_new)

    welcome_text = texts.get_text("welcome", lang, bot_username=config.BOT_USERNAME)

    if is_new:
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="O'zbekcha", callback_data="setlang:uz", icon_custom_emoji_id=config.PREMIUM_EMOJIS["UZ"]),
            InlineKeyboardButton(text="Русский",   callback_data="setlang:ru", icon_custom_emoji_id=config.PREMIUM_EMOJIS["RU"]),
            InlineKeyboardButton(text="English",   callback_data="setlang:en", icon_custom_emoji_id=config.PREMIUM_EMOJIS["US"]),
        ]])
        await message.answer(welcome_text, reply_markup=kb, parse_mode="HTML")
    else:
        await message.answer(welcome_text, parse_mode="HTML")


# ─── /lang Command ──────────────────────────────────────────────────────────

@router.message(Command("lang"))
async def cmd_lang(message: types.Message):
    if not message.from_user:
        return
    lang = await get_lang(message.from_user.id)
    await message.answer(
        texts.get_text("select_lang", lang),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="O'zbekcha", callback_data="setlang:uz", icon_custom_emoji_id=config.PREMIUM_EMOJIS["UZ"]),
            InlineKeyboardButton(text="Русский",   callback_data="setlang:ru", icon_custom_emoji_id=config.PREMIUM_EMOJIS["RU"]),
            InlineKeyboardButton(text="English",   callback_data="setlang:en", icon_custom_emoji_id=config.PREMIUM_EMOJIS["US"]),
        ]])
    )

@router.callback_query(F.data.startswith("setlang:"))
async def handle_set_lang(callback: CallbackQuery):
    if not callback.data or not isinstance(callback.message, types.Message):
        return
    new_lang = callback.data.split(":")[1]
    await db.set_user_lang(callback.from_user.id, new_lang)
    await callback.answer(texts.strip_html(texts.get_text("lang_updated", new_lang)))
    await callback.message.edit_text(texts.get_text("help", new_lang), parse_mode="HTML")
    logger.info("🌐 Til o'zgartirildi: user_id={}, lang={}", callback.from_user.id, new_lang)


# ─── /help Command ──────────────────────────────────────────────────────────

@router.message(Command("help"))
async def cmd_help(message: types.Message):
    if not message.from_user:
        return
    lang = await get_lang(message.from_user.id)
    await message.answer(texts.get_text("help", lang), parse_mode="HTML")


# ─── /format — Default format ────────────────────────────────────────────────

@router.message(Command("format"))
async def cmd_format(message: types.Message):
    if not message.from_user:
        return
    lang = await get_lang(message.from_user.id)
    current = await db.get_preferred_format(message.from_user.id)

    if current:
        prompt = texts.get_text("format_current", lang, fmt=current.upper())
    else:
        prompt = texts.get_text("format_not_set", lang)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=f"{'★ ' if current=='zip' else ''}ZIP",  callback_data="set_fmt:zip"),
            InlineKeyboardButton(text=f"{'★ ' if current=='tgs' else ''}TGS",  callback_data="set_fmt:tgs"),
            InlineKeyboardButton(text=f"{'★ ' if current=='gif' else ''}GIF",  callback_data="set_fmt:gif"),
        ],
        [
            InlineKeyboardButton(text=f"{'★ ' if current=='webp' else ''}WebP", callback_data="set_fmt:webp"),
            InlineKeyboardButton(text=f"{'★ ' if current=='png' else ''}PNG",  callback_data="set_fmt:png"),
            InlineKeyboardButton(text=f"{'★ ' if current=='mp4' else ''}MP4",  callback_data="set_fmt:mp4"),
        ],
        [InlineKeyboardButton(text=texts.get_text("format_none_btn", lang), callback_data="set_fmt:none",
                              icon_custom_emoji_id=config.PREMIUM_EMOJIS["ERROR"])],
    ])
    await message.answer(prompt, reply_markup=kb, parse_mode="HTML")

@router.callback_query(F.data.startswith("set_fmt:"))
async def handle_set_format(callback: CallbackQuery):
    if not callback.data or not isinstance(callback.message, types.Message):
        return
    lang = await get_lang(callback.from_user.id)
    fmt = callback.data.split(":")[1]
    if fmt == "none":
        await db.set_preferred_format(callback.from_user.id, None)
        await callback.answer(texts.strip_html(texts.get_text("format_cleared", lang)))
        await callback.message.edit_text(texts.get_text("format_cleared", lang), parse_mode="HTML")
    else:
        await db.set_preferred_format(callback.from_user.id, fmt)
        await callback.answer(texts.strip_html(texts.get_text("format_set", lang, fmt=fmt.upper())))
        await callback.message.edit_text(texts.get_text("format_set", lang, fmt=fmt.upper()), parse_mode="HTML")
    logger.info("🎯 Default format: user_id={}, fmt={}", callback.from_user.id, fmt)


# ─── /history Command ────────────────────────────────────────────────────────

@router.message(Command("history"))
async def cmd_history(message: types.Message):
    if not message.from_user:
        return
    view = await user_service.get_history_view(message.from_user.id, limit=10)
    await message.answer(view["text"], parse_mode="HTML")


# ─── /stats Command ──────────────────────────────────────────────────────────

@router.message(Command("stats"))
async def cmd_stats(message: types.Message):
    if not message.from_user:
        return
    view = await user_service.get_stats_view(message.from_user.id)
    await message.answer(view["text"], parse_mode="HTML")


# ─── /invite Command ─────────────────────────────────────────────────────────

@router.message(Command("invite"))
async def cmd_invite(message: types.Message):
    if not message.from_user:
        return
    view = await user_service.get_invite_view(message.from_user.id)
    await message.answer(view["text"], parse_mode="HTML")


# ─── Custom Emoji & Sticker Handlers ────────────────────────────────────────

def _build_batch_keyboard(batch_uuid: str) -> InlineKeyboardMarkup:
    _icons = {
        "zip": "5778672437122045013", "gif": "5944777041709633960",
        "mp4": "5258077307985207053", "webp": "6030466823290360017",
        "png": "6030466823290360017",
    }
    def btn(label, fmt):
        return InlineKeyboardButton(text=label, callback_data=f"bfmt:{fmt}:{batch_uuid}", icon_custom_emoji_id=_icons[fmt])
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("ZIP", "zip"), btn("GIF", "gif"), btn("MP4", "mp4")],
        [btn("WebP", "webp"), btn("PNG", "png")],
        [InlineKeyboardButton(text="ALL", callback_data=f"bfmt:all:{batch_uuid}", icon_custom_emoji_id="5348095454527635884")],
    ])


@router.message(F.text & F.text.regexp(r'(?:https?://)?t\.me/(?:addstickers|addemoji)/([a-zA-Z0-9_]+)', flags=re.IGNORECASE))
async def handle_pack_link_msg(message: types.Message, bot: Bot):
    if not message.from_user or not message.text:
        return

    match = re.search(r'(?:https?://)?t\.me/(?:addstickers|addemoji)/([a-zA-Z0-9_]+)', message.text, re.IGNORECASE)
    if not match:
        return

    set_name = match.group(1)
    logger.info("🔗 Pack link: user_id={}, pack={}", message.from_user.id, set_name)

    lang = await get_lang(message.from_user.id)

    try:
        sticker_set = await bot.get_sticker_set(name=set_name)
        total = len(sticker_set.stickers)
        capped = min(total, config.MAX_PACK_EMOJIS)
        estimated_mb = round(capped * 0.015, 1)  # ~15KB per TGS (average actual size)

        text = texts.get_text("pack_preview", lang,
            name=sticker_set.title,
            count=total,
            size=estimated_mb,
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=texts.get_text("pack_confirm", lang),    callback_data=f"pack:{set_name}",
                                 icon_custom_emoji_id=config.PREMIUM_EMOJIS["CHECK"]),
            InlineKeyboardButton(text=texts.get_text("pack_cancel_btn", lang), callback_data="pack_cancel",
                                 icon_custom_emoji_id=config.PREMIUM_EMOJIS["ERROR"]),
        ]])
        await message.answer(text, reply_markup=kb, parse_mode="HTML")
    except Exception as e:
        logger.error("Pack link preview error: {}", e)
        await message.answer(texts.get_text("error", lang, error=str(e)), parse_mode="HTML")


@router.message(F.entities)
async def handle_custom_emoji_msg(message: types.Message, bot: Bot):
    if not message.from_user:
        return
    custom_emojis = [e for e in (message.entities or []) if e.type == "custom_emoji"]
    if not custom_emojis:
        return

    lang = await get_lang(message.from_user.id)
    await db.add_user(
        message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
    )
    preferred_fmt = await db.get_preferred_format(message.from_user.id)

    # Deduplicate emoji IDs (bir xabarda 🌐🌐 → faqat bitta)
    seen: set[str] = set()
    unique: list[str] = []
    for e in custom_emojis:
        if e.custom_emoji_id and e.custom_emoji_id not in seen:
            seen.add(e.custom_emoji_id)
            unique.append(e.custom_emoji_id)
    unique = unique[:5]  # max 5

    logger.info("🎯 Custom emoji: user_id={}, count={}", message.from_user.id, len(unique))

    # Bir API chaqiruvida barcha stickerlarni olish
    sticker_list = await bot.get_custom_emoji_stickers(custom_emoji_ids=unique)
    if not sticker_list:
        return

    # ── Bitta emoji → oddiy format tanlash ──────────────────────────────────
    if len(sticker_list) == 1:
        sticker = sticker_list[0]
        emoji_id = unique[0]
        await db.log_emoji_usage(emoji_id)
        set_name = getattr(sticker, "set_name", None)
        stype = "tgs" if sticker.is_animated else ("webm" if sticker.is_video else "static_webp")
        await show_format_selection(message, sticker, emoji_id, lang,
                                    sticker_type=stype, set_name=set_name, preferred_fmt=preferred_fmt)
        return

    # ── Bir nechta emoji → batch mode ───────────────────────────────────────
    emojis_data = []
    for emoji_id, sticker in zip(unique, sticker_list):
        await db.log_emoji_usage(emoji_id)
        await db.save_file_id(emoji_id, sticker.file_id, getattr(sticker, "set_name", None))
        stype = "tgs" if sticker.is_animated else ("webm" if sticker.is_video else "static_webp")
        emojis_data.append({
            "id": emoji_id,
            "file_id": sticker.file_id,
            "sticker_type": stype,
            "set_name": getattr(sticker, "set_name", None),
        })

    batch_uuid = uuid.uuid4().hex  # 32 hex chars, callback safe (≤64 bytes)
    await config.redis_client.setex(
        f"batch:{batch_uuid}", 3600,
        json.dumps({"emojis": emojis_data}),
    )

    kb = _build_batch_keyboard(batch_uuid)
    prompt = texts.get_text("batch_select_format", lang, count=len(emojis_data))
    await message.reply(prompt, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data.startswith("bfmt:"))
async def handle_batch_format(callback: CallbackQuery, bot: Bot):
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

    await callback.answer(texts.get_text("batch_queued", lang, count=len(emojis)))
    await config.redis_client.delete(f"batch:{batch_uuid}")

    # Keyboard'ni o'chirish — qayta bosilmasin
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

    for emoji_info in emojis:
        sticker_id = emoji_info["id"]
        file_id    = emoji_info["file_id"]
        set_name   = emoji_info.get("set_name")

        status_msg = await callback.message.answer(
            texts.get_text("processing", lang, progress_bar=texts.get_progress_bar(10), percent=10),
            parse_mode="HTML",
        )
        workspace = create_workspace()
        raw_path = os.path.join(workspace, "raw_input.tgs")

        try:
            file = await bot.get_file(file_id)
            await bot.download_file(file.file_path or "", raw_path)
            actual_type = detect_sticker_type(raw_path)

            formats_to_do = resolve_output_formats(actual_type, fmt)

            from tasks import process_sticker_task
            process_sticker_task.delay(
                callback.message.chat.id,
                status_msg.message_id,
                actual_type,
                raw_path,
                formats_to_do,
                sticker_id,
                workspace,
                lang,
                set_name,
                False,  # show_reselect=False — batch uchun takroriy keyboard yo'q
            )
        except Exception as e:
            logger.error("Batch emoji {} error: {}", sticker_id, e)
            await status_msg.edit_text(
                texts.get_text("error", lang, error=str(e)[:100]), parse_mode="HTML"
            )


@router.message(F.sticker)
async def handle_sticker_msg(message: types.Message):
    if not message.from_user or not message.sticker:
        return
    sticker = message.sticker
    logger.info("🎨 Sticker: user_id={}, id={}", message.from_user.id, sticker.file_unique_id)

    await db.add_user(
        message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name
    )

    lang = await get_lang(message.from_user.id)
    preferred_fmt = await db.get_preferred_format(message.from_user.id)
    await db.log_emoji_usage(sticker.file_unique_id)

    if sticker.is_animated:
        stype = "tgs"
    elif sticker.is_video:
        stype = "webm"
    else:
        stype = "static_webp"

    await show_format_selection(message, sticker, sticker.file_unique_id, lang,
                                sticker_type=stype, set_name=sticker.set_name,
                                preferred_fmt=preferred_fmt)


@router.message(F.video | F.animation | (F.document.mime_type.startswith("video/")))
async def handle_video_msg(message: types.Message, bot: Bot):
    if not message.from_user:
        return
    logger.info("🎬 Video: user_id={}", message.from_user.id)
    lang = await get_lang(message.from_user.id)

    if message.video:
        file_obj: types.Video | types.Animation | types.Document = message.video
    elif message.animation:
        file_obj = message.animation
    elif message.document:
        file_obj = message.document
    else:
        return

    status_msg = await message.answer(
        texts.get_text("processing_video", lang, progress_bar=texts.get_progress_bar(10), percent=10),
        parse_mode="HTML"
    )
    workspace = create_workspace()

    try:
        file_info = await bot.get_file(file_obj.file_id)
        raw_path = os.path.join(workspace, "raw_video")
        file_path = file_info.file_path or ""
        await bot.download_file(file_path, raw_path)

        from tasks import process_video_to_webm_task
        process_video_to_webm_task.delay(
            message.chat.id, status_msg.message_id, raw_path, workspace, lang
        )
    except Exception as e:
        logger.error("Error in handle_video_msg: {}", e)
        await status_msg.edit_text(texts.get_text("error", lang, error=str(e)), parse_mode="HTML")
        if os.path.exists(workspace):
            import shutil
            shutil.rmtree(workspace)


@router.message()
async def handle_any_msg(message: types.Message):
    user_id = message.from_user.id if message.from_user else None
    logger.debug("Unknown message: user_id={}, content_type={}", user_id, message.content_type)


# ─── Format Selection Keyboard ───────────────────────────────────────────────

async def show_format_selection(
    message: types.Message,
    sticker,
    sticker_id: str,
    lang: str,
    sticker_type: str = "tgs",
    set_name: str | None = None,
    preferred_fmt: str | None = None,
):
    await db.save_file_id(sticker_id, sticker.file_id, getattr(sticker, "set_name", None))
    kb = _build_format_keyboard(sticker_id, lang, sticker_type, set_name, preferred_fmt)
    if sticker_type == "static_webp":
        prompt = texts.get_text("select_format_static", lang)
    elif preferred_fmt:
        prompt = texts.get_text("select_format_default", lang, fmt=preferred_fmt.upper())
    else:
        prompt = texts.get_text("select_format", lang)
    await message.reply(prompt, reply_markup=kb, parse_mode="HTML")


# ─── Format Selection Callback ──────────────────────────────────────────────

@router.callback_query(F.data.startswith("fmt:"))
async def handle_format_selection(callback: CallbackQuery, bot: Bot):
    if not callback.data or not isinstance(callback.message, types.Message):
        return
    _, fmt, sticker_id = callback.data.split(":", 2)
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

    file_id, set_name = await db.get_file_info(sticker_id)

    if not file_id:
        logger.warning("Missing file_id for {}. Recovering...", sticker_id)
        try:
            stickers = await bot.get_custom_emoji_stickers(custom_emoji_ids=[sticker_id])
            if stickers:
                file_id = stickers[0].file_id
                await db.save_file_id(sticker_id, file_id)
            elif set_name:
                sticker_set = await bot.get_sticker_set(name=set_name)
                for s in sticker_set.stickers:
                    if s.file_unique_id == sticker_id:
                        file_id = s.file_id
                        await db.save_file_id(sticker_id, file_id, set_name)
                        break
            if not file_id:
                await callback.answer(texts.get_text("error_file_lost", lang), show_alert=True)
                return
        except Exception as e:
            logger.error("Recovery failed: {}", e)
            await callback.answer(texts.get_text("error_recovery", lang), show_alert=True)
            return

    # Cache check (single format)
    if fmt != "all":
        cached_id = await db.get_cached_file(sticker_id, fmt)
        if cached_id:
            logger.info("🚀 Cache Hit: {} for {}", fmt, sticker_id)
            try:
                if fmt == "mp4":
                    await callback.message.reply_video(cached_id, caption=f".{fmt.upper()}")
                else:
                    await callback.message.reply_document(cached_id, caption=f".{fmt.upper()}")
                await callback.answer(texts.get_text("done", lang))
                await db.log_download(callback.from_user.id, sticker_id, fmt, 0)
                return
            except Exception as e:
                logger.warning("Invalid cache {}:{}. Error: {}. Clearing...", sticker_id, fmt, e)
                await db.delete_from_cache(sticker_id, fmt)

    if config.render_semaphore.locked():
        await callback.answer(texts.get_text("queue", lang), show_alert=False)

    task = asyncio.create_task(
        process_selected_format(callback, bot, fmt, file_id, sticker_id, lang, set_name)
    )
    manager.register_task(callback.from_user.id, task)
    await callback.answer()


@router.callback_query(F.data == "cancel_proc")
async def handle_cancel(callback: CallbackQuery):
    if not isinstance(callback.message, types.Message):
        return
    lang = await get_lang(callback.from_user.id)
    if manager.cancel_task(callback.from_user.id):
        await callback.message.edit_text(texts.get_text("cancelled", lang), parse_mode="HTML")
    else:
        await callback.answer()


# ─── Core Processing ─────────────────────────────────────────────────────────

async def process_selected_format(callback, bot, fmt, file_id, sticker_id, lang, set_name=None):
    workspace = create_workspace()
    cancel_kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text=texts.get_text("cancel", lang),
            callback_data="cancel_proc",
            icon_custom_emoji_id="5852812849780362931"
        )
    ]])

    status_msg = await callback.message.edit_text(
        texts.get_text("processing", lang, progress_bar=texts.get_progress_bar(10), percent=10),
        reply_markup=cancel_kb,
        parse_mode="HTML",
    )

    async with config.render_semaphore:
        try:
            await status_msg.edit_text(
                texts.get_text("processing", lang, progress_bar=texts.get_progress_bar(20), percent=20),
                reply_markup=cancel_kb, parse_mode="HTML",
            )
            raw_path = os.path.join(workspace, "raw_input.tgs")
            file = await bot.get_file(file_id)
            await bot.download_file(file.file_path or "", raw_path)

            sticker_type = detect_sticker_type(raw_path)

            formats_to_do = resolve_output_formats(sticker_type, fmt)

            from tasks import process_sticker_task
            process_sticker_task.delay(
                callback.message.chat.id,
                status_msg.message_id,
                sticker_type,
                raw_path,
                formats_to_do,
                sticker_id,
                workspace,
                lang,
                set_name,
            )

        except Exception as e:
            logger.exception("Error in process_selected_format")
            await callback.message.answer(
                texts.get_text("error", lang, error=str(e)), parse_mode="HTML"
            )
            manager.unregister_task(callback.from_user.id)


# ─── Pack Preview & Download ─────────────────────────────────────────────────

@router.callback_query(F.data.startswith("pack_preview:"))
async def handle_pack_preview(callback: CallbackQuery, bot: Bot):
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

        text = texts.get_text("pack_preview", lang,
            name=sticker_set.title,
            count=total,
            size=estimated_mb,
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=texts.get_text("pack_confirm", lang),    callback_data=f"pack:{set_name}",
                                 icon_custom_emoji_id=config.PREMIUM_EMOJIS["CHECK"]),
            InlineKeyboardButton(text=texts.get_text("pack_cancel_btn", lang), callback_data="pack_cancel",
                                 icon_custom_emoji_id=config.PREMIUM_EMOJIS["ERROR"]),
        ]])
        await callback.message.answer(text, reply_markup=kb, parse_mode="HTML")
    except Exception as e:
        logger.error("Pack preview error: {}", e)
        await callback.message.answer(texts.get_text("error", lang, error=str(e)), parse_mode="HTML")


@router.callback_query(F.data == "pack_cancel")
async def handle_pack_cancel(callback: CallbackQuery):
    if isinstance(callback.message, types.Message):
        await callback.message.delete()
    await callback.answer()


@router.callback_query(F.data.startswith("pack:"))
async def handle_pack_download(callback: CallbackQuery, bot: Bot):
    if not callback.data or not isinstance(callback.message, types.Message):
        return
    set_name = callback.data.split(":")[1]
    lang = await get_lang(callback.from_user.id)
    await callback.answer()

    sticker_set = await bot.get_sticker_set(name=set_name)
    total = min(len(sticker_set.stickers), config.MAX_PACK_EMOJIS)
    status_msg = await callback.message.answer(
        texts.get_text("pack_loading", lang, current=0, total=total),
        parse_mode="HTML"
    )

    workspace = create_workspace()
    zip_path = os.path.join(workspace, f"{set_name}_full_pack.zip")

    try:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            for i, sticker in enumerate(sticker_set.stickers[:config.MAX_PACK_EMOJIS]):
                st_p = os.path.join(workspace, f"{sticker.file_unique_id}.tgs")
                file = await bot.get_file(sticker.file_id)
                await bot.download_file(file.file_path or "", st_p)
                zipf.write(st_p, f"{sticker.file_unique_id}.tgs")

                if i % 10 == 0 and i > 0:
                    try:
                        await status_msg.edit_text(
                            texts.get_text("pack_loading", lang, current=i, total=total),
                            parse_mode="HTML"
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
        await db.log_download(callback.from_user.id, set_name, "zip", 0)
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


# ─── Inline Mode ────────────────────────────────────────────────────────────

@router.inline_query()
async def handle_inline_query(inline_query: InlineQuery):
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
            )
        )
    ]
    await inline_query.answer(results, cache_time=3600)  # type: ignore[arg-type]
