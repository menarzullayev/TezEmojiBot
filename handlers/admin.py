from aiogram import Router, types, Bot, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import config
import db.database as db

router = Router()

def is_admin(user_id: int):
    return user_id in config.ADMIN_IDS

@router.message(Command("admin"))
async def cmd_admin(message: types.Message):
    if not is_admin(message.from_user.id):
        return
        
    stats_icon = config.get_emoji("STATS", "📊")
    user_icon = config.get_emoji("USER", "👤")
    rocket = config.get_emoji("ROCKET", "🚀")
    top_icon = config.get_emoji("TOP", "🔝")
    dot = config.get_emoji("DOT", "🔹")
    
    stats = db.get_global_stats()
    
    top_text = "\n".join([f"{dot} <code>{e[0]}</code>: {e[1]} marta" for e in stats["top_emojis"]])
    
    response = (
        f"{stats_icon} <b>Bot Statistikasi</b>\n\n"
        f"{user_icon} Foydalanuvchilar: <code>{stats['user_count']}</code>\n"
        f"{rocket} Jami yuklamalar: <code>{stats['total_uses']}</code>\n\n"
        f"{top_icon} <b>Top Emojilar:</b>\n"
        f"{top_text}\n\n"
        "<b>Buyruqlar:</b>\n"
        "<code>/broadcast [xabar]</code> - Hammaga xabar yuborish"
    )
    
    await message.answer(response, parse_mode="HTML")

@router.message(Command("broadcast"))
async def cmd_broadcast(message: types.Message, bot: Bot):
    if not is_admin(message.from_user.id):
        return
        
    broadcast_msg = message.text.replace("/broadcast", "").strip()
    if not broadcast_msg:
        error = config.get_emoji("ERROR", "❌")
        await message.answer(f"{error} Xabar matnini kiriting: <code>/broadcast Salom!</code>", parse_mode="HTML")
        return
        
    user_ids = db.get_all_user_ids()
    count = 0
    
    wait = config.get_emoji("WAIT", "⏳")
    status_msg = await message.answer(f"{wait} Xabar yuborilmoqda... (0/{len(user_ids)})", parse_mode="HTML")
    
    for uid in user_ids:
        try:
            await bot.send_message(uid, broadcast_msg)
            count += 1
        except Exception:
            pass
            
    check = config.get_emoji("CHECK", "✅")
    await status_msg.edit_text(f"{check} Xabar yuborildi! Jami: {count} ta foydalanuvchiga.", parse_mode="HTML")
