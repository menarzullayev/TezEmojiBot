import os
import zipfile
import asyncio
import time
from aiogram import Router, types, Bot, F
from aiogram.filters import Command
from aiogram.types import (
    FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton, 
    CallbackQuery, InlineQuery, InlineQueryResultArticle, InputTextMessageContent
)
from loguru import logger
import config
import db.database as db
import utils.texts as texts
import utils.manager as manager
from utils.processor import (
    process_tgs, export_to_raster, render_to_video,
    process_webm_to_raster, process_webm_to_video, process_webm_to_zip,
    clean_up_folder, create_workspace, get_branded_filename,
    detect_sticker_type
)

router = Router()

# ─── Helper: Get User Language ──────────────────────────────────────────────
async def get_lang(user_id):
    return await db.get_user_lang(user_id)

def get_msg_file_id(msg: types.Message):
    """Safely extracts file_id from message (document, animation, or video)."""
    if not msg: return None
    if msg.document: return msg.document.file_id
    if msg.animation: return msg.animation.file_id
    if msg.video: return msg.video.file_id
    return None

# ─── /start Command ─────────────────────────────────────────────────────────
@router.message(Command("start"))
async def cmd_start(message: types.Message):
    await db.add_user(
        message.from_user.id, 
        username=message.from_user.username, 
        first_name=message.from_user.first_name
    )
    lang = await get_lang(message.from_user.id)
    
    logger.info("👤 /start: user_id={}, username={}, lang={}", 
                message.from_user.id, message.from_user.username, lang)
    
    welcome_text = texts.get_text("welcome", lang, bot_username=config.BOT_USERNAME)
    
    # Language selection keyboard if first time or user wants to change
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🇺🇿 O'zbekcha", callback_data="setlang:uz"),
            InlineKeyboardButton(text="🇷🇺 Русский", callback_data="setlang:ru"),
            InlineKeyboardButton(text="🇺🇸 English", callback_data="setlang:en"),
        ]
    ])
    
    await message.answer(welcome_text, reply_markup=kb, parse_mode="HTML")

# ─── /lang Command ──────────────────────────────────────────────────────────
@router.message(Command("lang"))
async def cmd_lang(message: types.Message):
    lang = await get_lang(message.from_user.id)
    await message.answer(
        texts.get_text("select_lang", lang),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="🇺🇿 O'zbekcha", callback_data="setlang:uz"),
                InlineKeyboardButton(text="🇷🇺 Русский", callback_data="setlang:ru"),
                InlineKeyboardButton(text="🇺🇸 English", callback_data="setlang:en"),
            ]
        ])
    )

@router.callback_query(F.data.startswith("setlang:"))
async def handle_set_lang(callback: CallbackQuery):
    new_lang = callback.data.split(":")[1]
    await db.set_user_lang(callback.from_user.id, new_lang)
    await callback.answer(texts.get_text("lang_updated", new_lang))
    await callback.message.edit_text(texts.get_text("lang_updated", new_lang))
    logger.info("🌐 Til o'zgartirildi: user_id={}, lang={}", callback.from_user.id, new_lang)

# ─── /help Command ──────────────────────────────────────────────────────────
@router.message(Command("help"))
async def cmd_help(message: types.Message):
    lang = await get_lang(message.from_user.id)
    await message.answer(texts.get_text("help", lang), parse_mode="HTML")

# ─── Custom Emoji & Sticker Handlers ────────────────────────────────────────
@router.message(F.entities)
async def handle_custom_emoji_msg(message: types.Message, bot: Bot):
    logger.info("🎯 Custom emoji message: user_id={}, text='{}'", message.from_user.id, message.text)
    custom_emojis = [e for e in message.entities if e.type == "custom_emoji"]
    if not custom_emojis:
        logger.debug("No custom_emoji entities found in message")
        return

    lang = await get_lang(message.from_user.id)
    await db.add_user(
        message.from_user.id, 
        username=message.from_user.username, 
        first_name=message.from_user.first_name
    )

    for entity in custom_emojis:
        emoji_id = entity.custom_emoji_id
        await db.log_emoji_usage(emoji_id)
        
        logger.debug("Processing emoji_id={}", emoji_id)
        stickers = await bot.get_custom_emoji_stickers(custom_emoji_ids=[emoji_id])
        if not stickers: 
            logger.warning("No stickers found for emoji_id={}", emoji_id)
            continue
        sticker = stickers[0]
        
        await show_format_selection(message, sticker, emoji_id, lang)

@router.message(F.sticker)
async def handle_sticker_msg(message: types.Message, bot: Bot):
    logger.info("🎨 Sticker message: user_id={}, sticker_id={}", message.from_user.id, message.sticker.file_unique_id)
    await db.add_user(
        message.from_user.id, 
        username=message.from_user.username, 
        first_name=message.from_user.first_name
    )
    sticker = message.sticker
    if not sticker.is_animated and not sticker.is_video:
        lang = await get_lang(message.from_user.id)
        logger.info("Non-animated/video sticker ignored")
        await message.answer("Only animated/video stickers are supported!")
        return

    lang = await get_lang(message.from_user.id)
    await db.log_emoji_usage(sticker.file_unique_id)
    await show_format_selection(message, sticker, sticker.file_unique_id, lang)

@router.message()
async def handle_any_msg(message: types.Message):
    """Catch-all for debugging."""
    logger.debug("Received unknown message type: user_id={}, content_type={}, text='{}'", 
                 message.from_user.id, message.content_type, message.text)

async def show_format_selection(message: types.Message, sticker, sticker_id, lang):
    """Shows format selection keyboard."""
    # Save file_id to cache to avoid long callback_data
    await db.save_file_id(sticker_id, sticker.file_id)
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=".ZIP", callback_data=f"fmt:zip:{sticker_id}"),
            InlineKeyboardButton(text=".GIF", callback_data=f"fmt:gif:{sticker_id}"),
            InlineKeyboardButton(text=".MP4", callback_data=f"fmt:mp4:{sticker_id}"),
            InlineKeyboardButton(text=".WebP", callback_data=f"fmt:webp:{sticker_id}"),
        ],
        [InlineKeyboardButton(text="✅ ALL", callback_data=f"fmt:all:{sticker_id}")],
    ])
    
    await message.reply(texts.get_text("select_format", lang), reply_markup=kb)

# ─── Format Selection Callback ──────────────────────────────────────────────
@router.callback_query(F.data.startswith("fmt:"))
async def handle_format_selection(callback: CallbackQuery, bot: Bot):
    # fmt:type:unique_id
    _, fmt, sticker_id = callback.data.split(":")
    lang = await get_lang(callback.from_user.id)
    
    # Retrieve file_id from DB
    file_id = await db.get_file_id(sticker_id)
    if not file_id:
        logger.error("Missing file_id in cache for unique_id={}", sticker_id)
        # Try to recover if it's a custom emoji
        try:
            stickers = await bot.get_custom_emoji_stickers(custom_emoji_ids=[sticker_id])
            if stickers:
                file_id = stickers[0].file_id
            else:
                await callback.answer("Error: file_id lost", show_alert=True)
                return
        except Exception:
            await callback.answer("Error recovering file", show_alert=True)
            return
    
    # 1. Check Cache (Single Formats)
    if fmt != "all":
        cached_id = await db.get_cached_file(sticker_id, fmt)
        if cached_id:
            logger.info("🚀 Cache Hit: sending {} for {}", fmt, sticker_id)
            try:
                if fmt == "zip": await callback.message.reply_document(cached_id, caption=".ZIP (Arxiv)")
                elif fmt == "gif": await callback.message.reply_document(cached_id, caption=".GIF")
                elif fmt == "webp": await callback.message.reply_document(cached_id, caption=".WebP")
                elif fmt == "mp4": await callback.message.reply_video(cached_id, caption=".MP4")
                
                await callback.answer(texts.get_text("done", lang))
                await db.log_download(callback.from_user.id, sticker_id, fmt, 0)
                return
            except Exception as e:
                logger.warning("❌ Invalid cache for {}:{}. Error: {}. Clearing...", sticker_id, fmt, e)
                await db.delete_from_cache(sticker_id, fmt)
                # Fall through to rendering

    # 2. Check semaphore
    if config.render_semaphore.locked():
        await callback.answer(texts.get_text("queue", lang), show_alert=False)
    
    # 3. Start task
    task = asyncio.create_task(process_selected_format(callback, bot, fmt, file_id, sticker_id, lang))
    manager.register_task(callback.from_user.id, task)
    await callback.answer()

@router.callback_query(F.data == "cancel_proc")
async def handle_cancel(callback: CallbackQuery):
    lang = await get_lang(callback.from_user.id)
    if manager.cancel_task(callback.from_user.id):
        await callback.message.edit_text(texts.get_text("cancelled", lang))
    else:
        await callback.answer()

# ─── Core Processing with Progress Bar ──────────────────────────────────────
async def process_selected_format(callback, bot, fmt, file_id, sticker_id, lang):
    workspace = create_workspace()
    status_msg = await callback.message.edit_text(
        texts.get_text("processing", lang, progress_bar=texts.get_progress_bar(10), percent=10),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=texts.get_text("cancel", lang), callback_data="cancel_proc")]
        ])
    )
    
    async with config.render_semaphore:
        try:
            # 1. Download (20%)
            await status_msg.edit_text(
                texts.get_text("processing", lang, progress_bar=texts.get_progress_bar(20), percent=20),
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=texts.get_text("cancel", lang), callback_data="cancel_proc")]])
            )
            raw_path = os.path.join(workspace, get_branded_filename(sticker_id, "tgs"))
            file = await bot.get_file(file_id)
            await bot.download_file(file.file_path, raw_path)
            
            sticker_type = detect_sticker_type(raw_path)
            loop = asyncio.get_event_loop()
            
            # Helper to update progress
            async def update_progress(p, task_name=""):
                try:
                    bar = texts.get_progress_bar(p)
                    txt = texts.get_text("processing", lang, progress_bar=bar, percent=p)
                    if task_name:
                        txt += f"\n{texts.get_text('converting', lang, format=task_name)}"
                    await status_msg.edit_text(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=texts.get_text("cancel", lang), callback_data="cancel_proc")]]))
                except Exception: pass

            formats_to_do = [fmt] if fmt != "all" else ["zip", "gif", "mp4", "webp"]
            results = {}

            # Processing loop
            step_size = 70 / len(formats_to_do)
            current_p = 20
            
            for i, f in enumerate(formats_to_do):
                current_p += step_size
                await update_progress(int(current_p), f)
                
                res_path = os.path.join(workspace, get_branded_filename(sticker_id, f))
                
                if sticker_type == 'tgs':
                    if f == "zip":
                        json_path = os.path.join(workspace, get_branded_filename(sticker_id, "json"))
                        results["zip"] = await loop.run_in_executor(None, process_tgs, raw_path, json_path, res_path)
                    elif f == "gif" or f == "webp":
                        gif_path = os.path.join(workspace, get_branded_filename(sticker_id, "gif"))
                        webp_path = os.path.join(workspace, get_branded_filename(sticker_id, "webp"))
                        results["raster"] = await asyncio.wait_for(loop.run_in_executor(None, export_to_raster, raw_path, gif_path, webp_path), timeout=config.RENDER_TIMEOUT)
                    elif f == "mp4":
                        results["mp4"] = await asyncio.wait_for(loop.run_in_executor(None, render_to_video, raw_path, res_path), timeout=config.RENDER_TIMEOUT)
                else:  # webm
                    if f == "zip":
                        results["zip"] = await loop.run_in_executor(None, process_webm_to_zip, raw_path, res_path)
                    elif f == "gif" or f == "webp":
                        gif_path = os.path.join(workspace, get_branded_filename(sticker_id, "gif"))
                        webp_path = os.path.join(workspace, get_branded_filename(sticker_id, "webp"))
                        results["raster"] = await loop.run_in_executor(None, process_webm_to_raster, raw_path, gif_path, webp_path)
                    elif f == "mp4":
                        results["mp4"] = await loop.run_in_executor(None, process_webm_to_video, raw_path, res_path)

            # Sending results (90%)
            await update_progress(90)
            
            # ZIP
            if "zip" in formats_to_do:
                zip_p = os.path.join(workspace, get_branded_filename(sticker_id, "zip"))
                if os.path.exists(zip_p):
                    sent = await callback.message.reply_document(FSInputFile(zip_p), caption=".ZIP (Arxiv)")
                    fid = get_msg_file_id(sent)
                    if fid: await db.save_to_cache(sticker_id, "zip", fid)
            
            # Raster (GIF/WebP)
            if "gif" in formats_to_do or "webp" in formats_to_do or "all" in formats_to_do:
                gp = os.path.join(workspace, get_branded_filename(sticker_id, "gif"))
                wp = os.path.join(workspace, get_branded_filename(sticker_id, "webp"))
                if "webp" in formats_to_do or fmt == "all":
                    if os.path.exists(wp): 
                        sent = await callback.message.reply_document(FSInputFile(wp), caption=".WebP")
                        fid = get_msg_file_id(sent)
                        if fid: await db.save_to_cache(sticker_id, "webp", fid)
                if "gif" in formats_to_do or fmt == "all":
                    if os.path.exists(gp): 
                        sent = await callback.message.reply_document(FSInputFile(gp), caption=".GIF")
                        fid = get_msg_file_id(sent)
                        if fid: await db.save_to_cache(sticker_id, "gif", fid)

            # Video
            if "mp4" in formats_to_do:
                vp = os.path.join(workspace, get_branded_filename(sticker_id, "mp4"))
                if os.path.exists(vp):
                    sent = await callback.message.reply_video(FSInputFile(vp), caption=".MP4", supports_streaming=True)
                    fid = get_msg_file_id(sent)
                    if fid: await db.save_to_cache(sticker_id, "mp4", fid)

            # Log results to downloads table
            for format_done in formats_to_do:
                res_file_val = os.path.join(workspace, get_branded_filename(sticker_id, format_done))
                f_size = os.path.getsize(res_file_val) if os.path.exists(res_file_val) else 0
                await db.log_download(callback.from_user.id, sticker_id, format_done, f_size)

            await status_msg.edit_text(texts.get_text("done", lang))
            
        except asyncio.CancelledError:
            logger.info("User {} cancelled the task", callback.from_user.id)
            # Message is already updated by the handler
        except Exception as e:
            logger.error("Processing error: {}", e)
            await status_msg.edit_text(texts.get_text("error", lang, error=str(e)))
        finally:
            clean_up_folder(workspace)
            manager.unregister_task(callback.from_user.id)

# ─── Inline Mode ────────────────────────────────────────────────────────────
@router.inline_query()
async def handle_inline_query(inline_query: InlineQuery):
    query = inline_query.query or ""
    # For now, just a simple informative result to encourage using the bot
    lang = await get_lang(inline_query.from_user.id)
    
    results = [
        InlineQueryResultArticle(
            id="info",
            title="TezEmojiBot — Premium Emoji Downloader",
            description="Send a premium emoji in private chat to convert!",
            input_message_content=InputTextMessageContent(
                message_text=f"Check out {config.BOT_USERNAME} for premium emoji downloads!"
            )
        )
    ]
    await inline_query.answer(results, cache_time=3600)

# ─── Pack Download (Localized) ──────────────────────────────────────────────
@router.callback_query(F.data.startswith("pack:"))
async def handle_pack_download(callback: CallbackQuery, bot: Bot):
    set_name = callback.data.split(":")[1]
    lang = await get_lang(callback.from_user.id)
    await callback.answer()
    
    sticker_set = await bot.get_sticker_set(name=set_name)
    total = min(len(sticker_set.stickers), config.MAX_PACK_EMOJIS)
    status_msg = await callback.message.answer(
        texts.get_text("pack_loading", lang, current=0, total=total),
        parse_mode="HTML"
    )
    
    # ... rest of pack logic (re-implementing the progress update with new texts)
    workspace = create_workspace()
    zip_path = os.path.join(workspace, f"{set_name}_full_pack.zip")
    
    try:
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for i, sticker in enumerate(sticker_set.stickers[:config.MAX_PACK_EMOJIS]):
                st_p = os.path.join(workspace, f"{sticker.file_unique_id}.tgs")
                file = await bot.get_file(sticker.file_id)
                await bot.download_file(file.file_path, st_p)
                zipf.write(st_p, f"{sticker.file_unique_id}.tgs")
                
                if i % 10 == 0 and i > 0:
                    try: 
                        await status_msg.edit_text(texts.get_text("pack_loading", lang, current=i, total=total))
                    except: pass

        await callback.message.reply_document(
            FSInputFile(zip_path), 
            caption=f"📦 {set_name} pack"
        )
    except Exception as e:
        await callback.message.answer(f"Error: {e}")
    finally:
        clean_up_folder(workspace)
        try: await status_msg.delete() 
        except: pass
