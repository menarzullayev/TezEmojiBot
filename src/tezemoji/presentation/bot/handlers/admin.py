import random
import string
import time

from aiogram import Bot, Router, types
from aiogram.filters import Command
from loguru import logger

import config
import db.database as db
from tezemoji.modules.admin.application import admin_service
from utils.limits import MONTHS_MAP, VALID_MONTHS
from utils.logger import get_recent_errors

router = Router()


# ─── /admin — Statistika ────────────────────────────────────────────────────
@router.message(Command("admin"))
async def cmd_admin(message: types.Message):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return

    stats_icon = config.get_emoji("STATS", "📊")
    user_icon = config.get_emoji("USER", "👤")
    rocket = config.get_emoji("ROCKET", "🚀")
    top_icon = config.get_emoji("TOP", "🔝")
    dot = config.get_emoji("DOT", "🔹")

    stats = await admin_service.get_admin_dashboard()

    # Calculate Cache Hit Rate
    top_text = "\n".join([f"{dot} <code>{e[0]}</code>: {e[1]} marta" for e in stats["top_emojis"]])

    response = (
        f"{stats_icon} <b>Bot Statistikasi</b>\n\n"
        f"{user_icon} Foydalanuvchilar: <code>{stats['user_count']}</code>\n"
        f"{rocket} Jami urinishlar: <code>{stats['total_uses']}</code>\n\n"
        f"⚡ <b>Kesh Tizimi:</b>\n"
        f"🎯 Hit Rate: <code>{stats['hit_rate']:.1f}%</code>\n"
        f"📂 Keshda: <code>{stats['cached_count']}</code> ta fayl\n\n"
        f"{top_icon} <b>Top Emojilar:</b>\n"
        f"{top_text}\n\n"
        "<b>Buyruqlar:</b>\n"
        "<code>/broadcast [xabar]</code> - Xabar yuborish\n"
        "<code>/clearcache</code> - Keshni tozalash\n"
        "<code>/errors</code> - Oxirgi xatolar\n"
        "<code>/ping</code> - Bot sog'ligi\n"
        "<code>/givepremium &lt;id&gt; &lt;months&gt;</code> - Premium berish\n"
        "<code>/revokepremium &lt;id&gt;</code> - Premiumni bekor qilish\n"
        "<code>/genpromo &lt;months&gt; [max_uses] [days]</code> - Promo kod\n"
        "<code>/listpromos</code> - Promo kodlar ro'yxati\n"
        "<code>/delpromo &lt;CODE&gt;</code> - Promo kodni o'chirish"
    )

    logger.info("Admin panel: user_id={}", message.from_user.id)  # from_user checked above
    await message.answer(response, parse_mode="HTML")


# ─── /broadcast — Hammaga xabar ─────────────────────────────────────────────
@router.message(Command("broadcast"))
async def cmd_broadcast(message: types.Message, bot: Bot):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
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
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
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
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return

    # Javob vaqtini hisoblash
    start = time.time()
    msg = await message.answer("🏓 Pong!")
    latency = round((time.time() - start) * 1000)

    # Uptime
    snapshot = await admin_service.get_runtime_health_snapshot()
    uptime_str = snapshot["uptime"]
    mem_mb = snapshot["memory_mb"]
    cpu_pct = snapshot["cpu_percent"]
    temp_count = snapshot["temp_count"]
    stats = snapshot["stats"]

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
        f"{python_icon} <b>Python:</b> {snapshot['python_version']}\n"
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
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return

    await db.clear_cache()
    await message.answer("🧹 Barcha kesh (Redis + SQLite) muvaffaqiyatli tozalandi!", parse_mode="HTML")


# ─── /givepremium — Premium berish ───────────────────────────────────────────
@router.message(Command("givepremium"))
async def cmd_give_premium(message: types.Message):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return
    valid_str = "/".join(str(m) for m in VALID_MONTHS)
    args = (message.text or "").split()[1:]
    if len(args) < 2:
        await message.answer(
            f"❌ Foydalanish: <code>/givepremium &lt;user_id&gt; &lt;months&gt;</code>\n"
            f"Oylar: <b>{valid_str}</b>\n"
            f"Misol: <code>/givepremium 123456789 3</code>",
            parse_mode="HTML",
        )
        return
    try:
        uid = int(args[0])
        months = int(args[1])
    except ValueError:
        await message.answer("❌ user_id va months butun son bo'lishi kerak.", parse_mode="HTML")
        return
    if months not in VALID_MONTHS:
        await message.answer(
            f"❌ Noto'g'ri muddat. Ruxsat etilgan oylar: <b>{valid_str}</b>",
            parse_mode="HTML",
        )
        return
    days = MONTHS_MAP[months]
    await db.activate_premium(uid, days, stars=0, charge_id="admin_gift")
    await message.answer(
        f"✅ User <code>{uid}</code> ga <b>{months} oylik</b> ({days} kun) Premium berildi.",
        parse_mode="HTML",
    )
    logger.info("Admin givepremium: admin={}, user={}, months={}, days={}", message.from_user.id, uid, months, days)


# ─── /genpromo — Promo kod yaratish ──────────────────────────────────────────
def _gen_code() -> str:
    chars = string.ascii_uppercase + string.digits
    return "TEZ-" + "".join(random.choices(chars, k=6))


@router.message(Command("genpromo"))
async def cmd_gen_promo(message: types.Message):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return
    valid_str = "/".join(str(m) for m in VALID_MONTHS)
    args = (message.text or "").split()[1:]
    if not args:
        await message.answer(
            f"❌ Foydalanish: <code>/genpromo &lt;months&gt; [max_uses] [valid_days]</code>\n"
            f"Oylar: <b>{valid_str}</b>\n"
            f"Misol: <code>/genpromo 1 10 30</code> → 10 ta foydalanuvchi, 30 kun amal qiladi",
            parse_mode="HTML",
        )
        return
    try:
        months = int(args[0])
        max_uses = int(args[1]) if len(args) > 1 else 1
        valid_days = int(args[2]) if len(args) > 2 else None
    except ValueError:
        await message.answer("❌ Barcha parametrlar butun son bo'lishi kerak.", parse_mode="HTML")
        return
    if months not in VALID_MONTHS:
        await message.answer(
            f"❌ Noto'g'ri muddat. Ruxsat etilgan oylar: <b>{valid_str}</b>",
            parse_mode="HTML",
        )
        return
    code = _gen_code()
    await db.create_promo_code(code, months, max_uses, valid_days, message.from_user.id)
    expire_info = f"{valid_days} kun" if valid_days else "muddatsiz"
    await message.answer(
        f"✅ Promo kod yaratildi!\n\n"
        f"🔑 Kod: <code>{code}</code>\n"
        f"💎 Muddat: <b>{months} oy</b>\n"
        f"👥 Max foydalanish: <b>{max_uses}</b>\n"
        f"⏳ Amal qilish muddati: <b>{expire_info}</b>",
        parse_mode="HTML",
    )
    logger.info("Admin genpromo: admin={}, code={}, months={}, max_uses={}", message.from_user.id, code, months, max_uses)


# ─── /listpromos — Promo kodlar ro'yxati ─────────────────────────────────────
@router.message(Command("listpromos"))
async def cmd_list_promos(message: types.Message):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return
    promos = await db.get_active_promos()
    if not promos:
        await message.answer("📋 Promo kodlar yo'q.", parse_mode="HTML")
        return
    lines = ["📋 <b>Promo kodlar:</b>\n"]
    for p in promos:
        status = "✅" if p["is_active"] else "❌"
        exp = p["expires_at"].strftime("%d.%m.%Y") if p["expires_at"] else "∞"
        lines.append(
            f"{status} <code>{p['code']}</code> — {p['months']} oy — "
            f"{p['used_count']}/{p['max_uses']} — до {exp}"
        )
    await message.answer("\n".join(lines), parse_mode="HTML")


# ─── /delpromo — Promo kodni o'chirish ───────────────────────────────────────
@router.message(Command("delpromo"))
async def cmd_del_promo(message: types.Message):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return
    args = (message.text or "").split()[1:]
    if not args:
        await message.answer(
            "❌ Foydalanish: <code>/delpromo &lt;CODE&gt;</code>",
            parse_mode="HTML",
        )
        return
    code = args[0].strip().upper()
    ok = await db.deactivate_promo(code)
    if ok:
        await message.answer(f"✅ Promo kod <code>{code}</code> o'chirildi.", parse_mode="HTML")
    else:
        await message.answer(f"❌ Promo kod <code>{code}</code> topilmadi.", parse_mode="HTML")
    logger.info("Admin delpromo: admin={}, code={}, ok={}", message.from_user.id, code, ok)


# ─── /revokepremium — Premiumni bekor qilish ─────────────────────────────────
@router.message(Command("revokepremium"))
async def cmd_revoke_premium(message: types.Message):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return
    args = (message.text or "").split()[1:]
    if not args:
        await message.answer(
            "❌ Foydalanish: <code>/revokepremium &lt;user_id&gt;</code>",
            parse_mode="HTML",
        )
        return
    try:
        uid = int(args[0])
    except ValueError:
        await message.answer("❌ user_id butun son bo'lishi kerak.", parse_mode="HTML")
        return

    async with db.db_session() as conn:
        await conn.execute(
            "UPDATE users SET is_premium = FALSE, premium_until = NULL WHERE user_id = $1",
            uid,
        )
    await message.answer(
        f"✅ User <code>{uid}</code> premiumdan chiqarildi.",
        parse_mode="HTML",
    )
    logger.info("Admin revokepremium: admin={}, user={}", message.from_user.id, uid)
