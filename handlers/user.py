import os
import zipfile
import asyncio
import time
from aiogram import Router, types, Bot, F, Dispatcher
from aiogram.filters import Command
from aiogram.types import FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from loguru import logger
import config
import db.database as db
from utils.processor import (
    process_tgs, export_to_raster, render_to_video,
    clean_up_folder, create_workspace, get_branded_filename,
    detect_sticker_type
)

router = Router()

@router.message(Command("start"))
async def cmd_start(message: types.Message):
    db.add_user(message.from_user.id)
    wave = config.get_emoji("WAVE", "👋")
    check = config.get_emoji("CHECK", "✅")

    logger.info("👤 /start: user_id={}, username={}",
                message.from_user.id, message.from_user.username)

    await message.answer(
        f"{wave} Salom! Men {config.BOT_USERNAME} man.\n\n"
        "Menga premium emoji yoki stiker yuboring, men sizga barcha formatlarda taqdim etaman:\n"
        f"{check} .zip (Arxiv)\n"
        f"{check} .tgs (Lottie)\n"
        f"{check} .webp (Rasm)\n"
        f"{check} .gif (Animatsiya)\n"
        f"{check} .mp4 (Video)\n\n"
        "Shuningdek, butun packni yuklab olishim ham mumkin!",
        parse_mode="HTML"
    )

@router.message(F.entities)
async def handle_custom_emoji(message: types.Message, bot: Bot):
    custom_emojis = [e for e in message.entities if e.type == "custom_emoji"]
    if not custom_emojis:
        return

    db.add_user(message.from_user.id)
    wait = config.get_emoji("WAIT", "⏳")

    for entity in custom_emojis:
        emoji_id = entity.custom_emoji_id
        db.log_emoji_usage(emoji_id)

        logger.info("🎯 Emoji so'rov: user_id={}, emoji_id={}", message.from_user.id, emoji_id)

        stickers = await bot.get_custom_emoji_stickers(custom_emoji_ids=[emoji_id])
        if not stickers: continue
        sticker = stickers[0]

        # Concurrency check
        if config.render_semaphore.locked():
            status_msg = await message.answer(f"{wait} Bot hozir band (navbatda turibsiz). Iltimos kuting...", parse_mode="HTML")
        else:
            status_msg = await message.answer(f"Tahlil qilinmoqda... {wait}", parse_mode="HTML")

        async with config.render_semaphore:
            if "navbatda" in status_msg.text:
                await status_msg.edit_text(f"Navbatingiz keldi! Tahlil boshlandi... {wait}", parse_mode="HTML")

            await process_and_send_sticker(message, bot, sticker, emoji_id)
            await status_msg.delete()

        # Show "Download Full Pack" button if it belongs to a set
        if sticker.set_name:
            gift = config.get_emoji("GIFT", "🎁")
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(
                    text="To'liq packni yuklash (.zip)",
                    callback_data=f"pack:{sticker.set_name}",
                    icon_custom_emoji_id=config.PREMIUM_EMOJIS["GIFT"]
                )]
            ])
            link = f"https://t.me/addemoji/{sticker.set_name}"
            await message.answer(
                f"Ushbu emoji <a href='{link}'>{sticker.set_name}</a> to'plamiga tegishli. Uni to'liq yuklab olishni xohlaysizmi?",
                reply_markup=kb,
                parse_mode="HTML"
            )

@router.message(F.sticker)
async def handle_sticker(message: types.Message, bot: Bot):
    db.add_user(message.from_user.id)
    sticker = message.sticker
    if not sticker.is_animated and not sticker.is_video:
        await message.answer("Faqat animatsiyali stikerlar / emojilar bilan ishlayman!")
        return

    logger.info("🎨 Stiker so'rov: user_id={}, sticker_id={}, set={}",
                message.from_user.id, sticker.file_unique_id, sticker.set_name)

    wait = config.get_emoji("WAIT", "⏳")

    if config.render_semaphore.locked():
        status_msg = await message.answer(f"{wait} Bot hozir band (navbatda turibsiz). Iltimos kuting...", parse_mode="HTML")
    else:
        status_msg = await message.answer(f"Stiker tahlil qilinmoqda... {wait}", parse_mode="HTML")

    db.log_emoji_usage(sticker.file_unique_id)

    async with config.render_semaphore:
        if "navbatda" in status_msg.text:
            await status_msg.edit_text(f"Navbatingiz keldi! Stiker tahlil qilinmoqda... {wait}", parse_mode="HTML")

        await process_and_send_sticker(message, bot, sticker, sticker.file_unique_id)
        await status_msg.delete()

    if sticker.set_name:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="To'liq packni yuklash (.zip)",
                callback_data=f"pack:{sticker.set_name}",
                icon_custom_emoji_id=config.PREMIUM_EMOJIS["GIFT"]
            )]
        ])
        link = f"https://t.me/addemoji/{sticker.set_name}"
        await message.answer(
            f"Bu stiker-pack: <a href='{link}'>{sticker.set_name}</a>. To'liq yuklaysizmi?",
            reply_markup=kb,
            parse_mode="HTML"
        )

async def process_and_send_sticker(message, bot, sticker, sticker_id):
    """Core logic to download, convert and send all formats using a unique workspace."""
    workspace = create_workspace()
    start_time = time.time()

    # Branded filenames
    raw_name = get_branded_filename(sticker_id, "tgs")
    zip_name = get_branded_filename(sticker_id, "zip")
    gif_name = get_branded_filename(sticker_id, "gif")
    webp_name = get_branded_filename(sticker_id, "webp")
    mp4_name = get_branded_filename(sticker_id, "mp4")

    # Absolute paths
    raw_path = os.path.join(workspace, raw_name)
    zip_path = os.path.join(workspace, zip_name)
    gif_path = os.path.join(workspace, gif_name)
    webp_path = os.path.join(workspace, webp_name)
    mp4_path = os.path.join(workspace, mp4_name)

    # Icons
    box = config.get_emoji("BOX", "📦")
    img_icon = config.get_emoji("IMAGE", "🖼")
    film = config.get_emoji("FILM", "🎞")
    vid = config.get_emoji("VIDEO", "📹")

    try:
        # Download
        file = await bot.get_file(sticker.file_id)
        await bot.download_file(file.file_path, raw_path)

        # Detect actual sticker type by file magic bytes
        sticker_type = detect_sticker_type(raw_path)
        loop = asyncio.get_event_loop()
        timeout = config.RENDER_TIMEOUT

        logger.debug("Render boshlandi: sticker_id={}, type={}", sticker_id, sticker_type)

        if sticker_type == 'tgs':
            # TGS (Lottie/gzip) — full conversion pipeline with timeout
            json_name = get_branded_filename(sticker_id, "json")
            json_path = os.path.join(workspace, json_name)
            tgs_path = raw_path

            tgs_ok = process_tgs(tgs_path, json_path, zip_path)

            # Raster export with timeout
            try:
                raster_ok = await asyncio.wait_for(
                    loop.run_in_executor(None, export_to_raster, tgs_path, gif_path, webp_path),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                logger.warning("⏰ Raster timeout: sticker_id={} ({}s)", sticker_id, timeout)
                raster_ok = False

            # Video render with timeout
            try:
                video_ok = await asyncio.wait_for(
                    loop.run_in_executor(None, render_to_video, tgs_path, mp4_path),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                logger.warning("⏰ Video timeout: sticker_id={} ({}s)", sticker_id, timeout)
                video_ok = False

            if tgs_ok and os.path.exists(zip_path):
                await message.reply_document(FSInputFile(zip_path), caption=f"{box} Arxiv (TGS + JSON)", parse_mode="HTML")
            else:
                await message.answer("❌ ZIP fayl yaratishda xatolik.")

            if raster_ok and os.path.exists(webp_path):
                await message.reply_document(FSInputFile(webp_path), caption=f"{img_icon} WebP formatida", parse_mode="HTML")
            else:
                await message.answer("❌ WebP formatiga o'tkazishda xatolik.")

            if raster_ok and os.path.exists(gif_path):
                await message.reply_document(FSInputFile(gif_path), caption=f"{film} GIF formatida", parse_mode="HTML")
            else:
                await message.answer("❌ GIF formatiga o'tkazishda xatolik.")

            if video_ok and os.path.exists(mp4_path):
                await message.reply_video(
                    FSInputFile(mp4_path),
                    caption=f"{vid} MP4 (Video) formatida",
                    width=512, height=512,
                    supports_streaming=True,
                    parse_mode="HTML"
                )
            else:
                await message.answer("❌ MP4 formatiga o'tkazishda xatolik.")

        else:
            # WebM (video sticker) — send directly, also pack into zip
            webm_name = get_branded_filename(sticker_id, "webm")
            webm_path = os.path.join(workspace, webm_name)
            os.rename(raw_path, webm_path)

            import zipfile as zf
            with zf.ZipFile(zip_path, 'w', zf.ZIP_DEFLATED) as zipf:
                zipf.write(webm_path, os.path.basename(webm_path))

            await message.reply_document(FSInputFile(zip_path), caption=f"{box} Arxiv (WebM)", parse_mode="HTML")
            await message.reply_video(
                FSInputFile(webm_path),
                caption=f"{vid} Video stiker (WebM)",
                supports_streaming=True,
                parse_mode="HTML"
            )

        elapsed = round(time.time() - start_time, 2)
        logger.info("✅ Yuborildi: user_id={}, sticker_id={}, type={}, vaqt={}s",
                     message.from_user.id, sticker_id, sticker_type, elapsed)

    except Exception as e:
        elapsed = round(time.time() - start_time, 2)
        logger.error("❌ Xatolik: user_id={}, sticker_id={}, xato={}, vaqt={}s",
                      message.from_user.id, sticker_id, e, elapsed)
        await message.answer(f"Xatolik: {e}")
    finally:
        clean_up_folder(workspace)


@router.callback_query(F.data.startswith("pack:"))
async def handle_pack_download(callback: CallbackQuery, bot: Bot):
    set_name = callback.data.split(":")[1]
    wait = config.get_emoji("WAIT", "⏳")
    await callback.answer(f"Pack tayyorlanmoqda...")

    logger.info("📦 Pack so'rov: user_id={}, set={}", callback.from_user.id, set_name)

    sticker_set = await bot.get_sticker_set(name=set_name)
    box = config.get_emoji("BOX", "📦")
    total = min(len(sticker_set.stickers), config.MAX_PACK_EMOJIS)
    status_msg = await callback.message.answer(
        f"{box} <code>{set_name}</code> packi yuklanmoqda (0/{total})...",
        parse_mode="HTML"
    )

    workspace = create_workspace()
    zip_path = os.path.join(workspace, f"{set_name}_full_pack.zip")
    last_text = ""

    try:
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for i, sticker in enumerate(sticker_set.stickers[:config.MAX_PACK_EMOJIS]):
                tgs_path = os.path.join(workspace, f"{sticker.file_unique_id}.tgs")
                file = await bot.get_file(sticker.file_id)
                await bot.download_file(file.file_path, tgs_path)
                zipf.write(tgs_path, f"{sticker.file_unique_id}.tgs")

                if i % 10 == 0:
                    new_text = f"{box} <code>{set_name}</code> packi yuklanmoqda ({i}/{total})..."
                    if new_text != last_text:
                        try:
                            await status_msg.edit_text(new_text, parse_mode="HTML")
                            last_text = new_text
                        except Exception:
                            pass

        gift = config.get_emoji("GIFT", "🎁")
        await callback.message.reply_document(
            FSInputFile(zip_path),
            caption=f"{gift} <code>{set_name}</code> packi muvaffaqiyatli tayyorlandi!",
            parse_mode="HTML"
        )
        logger.info("✅ Pack yuborildi: user_id={}, set={}, stickers={}",
                     callback.from_user.id, set_name, total)
    except Exception as e:
        logger.error("❌ Pack xatolik: user_id={}, set={}, xato={}",
                      callback.from_user.id, set_name, e)
        await callback.message.answer(f"Pack yuklashda xatolik: {e}")
    finally:
        clean_up_folder(workspace)
        try:
            await status_msg.delete()
        except Exception:
            pass
