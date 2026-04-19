import os
import platform
import time

import psutil
from aiogram import Bot, Router, types
from aiogram.filters import Command
from loguru import logger

import config
import db.database as db
from utils.logger import get_recent_errors

router = Router()

def is_admin(user_id: int):
    return user_id in config.ADMIN_IDS


def _format_uptime(seconds: float) -> str:
    """Sekundlarni odam o'qiydigan formatga o'tkazadi."""
    days = int(seconds // 86400)
    hours = int((seconds % 86400) // 3600)
    minutes = int((seconds % 3600) // 60)
    parts = []
    if days:
        parts.append(f"{days}k")
    if hours:
        parts.append(f"{hours}s")
    parts.append(f"{minutes}d")
    return " ".join(parts)


# ─── /admin — Statistika ────────────────────────────────────────────────────
@router.message(Command("admin"))
async def cmd_admin(message: types.Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    stats_icon = config.get_emoji("STATS", "📊")
    user_icon = config.get_emoji("USER", "👤")
    rocket = config.get_emoji("ROCKET", "🚀")
    top_icon = config.get_emoji("TOP", "🔝")
    dot = config.get_emoji("DOT", "🔹")

    stats = await db.get_global_stats()

    # Calculate Cache Hit Rate
    total_cache_events = stats["cache_hits"] + stats["cache_misses"]
    hit_rate = (stats["cache_hits"] / total_cache_events * 100) if total_cache_events > 0 else 0

    top_text = "\n".join([f"{dot} <code>{e[0]}</code>: {e[1]} marta" for e in stats["top_emojis"]])

    response = (
        f"{stats_icon} <b>Bot Statistikasi</b>\n\n"
        f"{user_icon} Foydalanuvchilar: <code>{stats['user_count']}</code>\n"
        f"{rocket} Jami urinishlar: <code>{stats['total_uses']}</code>\n\n"
        f"⚡ <b>Kesh Tizimi:</b>\n"
        f"🎯 Hit Rate: <code>{hit_rate:.1f}%</code>\n"
        f"📂 Keshda: <code>{stats['cached_count']}</code> ta fayl\n\n"
        f"{top_icon} <b>Top Emojilar:</b>\n"
        f"{top_text}\n\n"
        "<b>Buyruqlar:</b>\n"
        "<code>/broadcast [xabar]</code> - Xabar yuborish\n"
        "<code>/clearcache</code> - Keshni tozalash\n"
        "<code>/errors</code> - Oxirgi xatolar\n"
        "<code>/ping</code> - Bot sog'ligi"
    )

    logger.info("Admin panel: user_id={}", message.from_user.id)  # from_user checked above
    await message.answer(response, parse_mode="HTML")


# ─── /broadcast — Hammaga xabar ─────────────────────────────────────────────
@router.message(Command("broadcast"))
async def cmd_broadcast(message: types.Message, bot: Bot):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    broadcast_msg = (message.text or "").replace("/broadcast", "").strip()
    if not broadcast_msg:
        error = config.get_emoji("ERROR", "❌")
        await message.answer(f"{error} Xabar matnini kiriting: <code>/broadcast Salom!</code>", parse_mode="HTML")
        return

    user_ids = await db.get_all_user_ids()
    count = 0
    failed = 0

    wait = config.get_emoji("WAIT", "⏳")
    status_msg = await message.answer(f"{wait} Xabar yuborilmoqda... (0/{len(user_ids)})", parse_mode="HTML")

    for uid in user_ids:
        try:
            await bot.send_message(uid, broadcast_msg)
            count += 1
        except Exception:
            failed += 1

    check = config.get_emoji("CHECK", "✅")
    await status_msg.edit_text(
        f"{check} Xabar yuborildi!\n"
        f"✅ Muvaffaqiyatli: {count}\n"
        f"❌ Xatolik: {failed}\n"
        f"📊 Jami: {len(user_ids)}",
        parse_mode="HTML"
    )
    logger.info("Broadcast: admin={}, muvaffaqiyatli={}, xatolik={}", message.from_user.id, count, failed)  # from_user checked above


# ─── /errors — Oxirgi xatolar ───────────────────────────────────────────────
@router.message(Command("errors"))
async def cmd_errors(message: types.Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    errors = get_recent_errors(10)

    if not errors:
        check = config.get_emoji("CHECK", "✅")
        await message.answer(f"{check} Xatolar ro'yxati bo'sh! Bot sog'lom ishlayapti.", parse_mode="HTML")
        return

    error_icon = config.get_emoji("ERROR", "❌")
    lines = [f"{error_icon} <b>Oxirgi {len(errors)} ta xato:</b>\n"]

    for i, err in enumerate(errors, 1):
        lines.append(
            f"<b>{i}.</b> 🕐 {err['time']}\n"
            f"   📍 {err['module']}.{err['function']}:{err['line']}\n"
            f"   💬 <code>{err['message'][:200]}</code>\n"
        )

    await message.answer("\n".join(lines), parse_mode="HTML")
    logger.info("/errors: admin={}, xatolar_soni={}", message.from_user.id, len(errors))  # from_user checked above


# ─── /ping — Health check ───────────────────────────────────────────────────
@router.message(Command("ping"))
async def cmd_ping(message: types.Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    # Javob vaqtini hisoblash
    start = time.time()
    msg = await message.answer("🏓 Pong!")
    latency = round((time.time() - start) * 1000)

    # Uptime
    uptime = time.time() - config.BOT_START_TIME
    uptime_str = _format_uptime(uptime)

    # Tizim resurslari
    try:
        process = psutil.Process(os.getpid())
        mem_mb = round(process.memory_info().rss / 1024 / 1024, 1)
        cpu_pct = process.cpu_percent(interval=0.1)
    except Exception:
        mem_mb = "?"
        cpu_pct = "?"

    # Temp papka holati
    temp_dir = config.TEMP_DIR
    temp_count = len(os.listdir(temp_dir)) if os.path.exists(temp_dir) else 0

    # DB stats
    stats = await db.get_global_stats()

    # Emojilar
    latency_icon = config.get_emoji("PING", "🏓")
    uptime_icon = config.get_emoji("UPTIME", "⏱")
    python_icon = config.get_emoji("PYTHON", "🐍")
    ram_icon = config.get_emoji("RAM", "💾")
    cpu_icon = config.get_emoji("CPU", "⚡")
    temp_icon = config.get_emoji("TEMP", "📂")
    user_icon = config.get_emoji("USER", "👥")
    stats_icon = config.get_emoji("STATS", "📊")
    rocket = config.get_emoji("ROCKET", "🚀")
    check = config.get_emoji("CHECK", "✅")

    await msg.edit_text(
        f"{rocket} <b>Bot Health Check</b>\n\n"
        f"{check} <b>Holat:</b> Ishlayapti\n"
        f"{latency_icon} <b>Latency:</b> {latency}ms\n"
        f"{uptime_icon} <b>Uptime:</b> {uptime_str}\n"
        f"{python_icon} <b>Python:</b> {platform.python_version()}\n"
        f"{ram_icon} <b>RAM:</b> {mem_mb} MB\n"
        f"{cpu_icon} <b>CPU:</b> {cpu_pct}%\n"
        f"{temp_icon} <b>Temp fayllar:</b> {temp_count}\n"
        f"{user_icon} <b>Foydalanuvchilar:</b> {stats['user_count']}\n"
        f"{stats_icon} <b>Kesh Hit:</b> {stats['cache_hits']} / <b>Miss:</b> {stats['cache_misses']}",
        parse_mode="HTML"
    )
    logger.info("/ping: latency={}ms, mem={}MB, uptime={}", latency, mem_mb, uptime_str)  # from_user checked above

# ─── /clearcache — Keshni tozalash ───────────────────────────────────────────
@router.message(Command("clearcache"))
async def cmd_clear_cache(message: types.Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return
    
    await db.clear_cache()
    await message.answer("🧹 Barcha kesh (Redis + SQLite) muvaffaqiyatli tozalandi!", parse_mode="HTML")
