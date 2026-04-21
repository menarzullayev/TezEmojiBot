from __future__ import annotations

import random
import string
import os
import platform
import time

import psutil

from tezemoji.config import settings as config
from tezemoji.infrastructure.db.repositories import analytics_repository, premium_repository
from tezemoji.infrastructure.observability.logger import get_recent_errors
from tezemoji.modules.premium.application.limits import MONTHS_MAP, VALID_MONTHS


def is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS


def format_uptime(seconds: float) -> str:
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


async def get_admin_dashboard() -> dict:
    stats = await analytics_repository.get_global_stats()
    total_cache_events = stats["cache_hits"] + stats["cache_misses"]
    stats["hit_rate"] = (stats["cache_hits"] / total_cache_events * 100) if total_cache_events > 0 else 0
    return stats


def build_admin_dashboard_text(stats: dict) -> str:
    stats_icon = config.get_emoji("STATS", "📊")
    user_icon = config.get_emoji("USER", "👤")
    rocket = config.get_emoji("ROCKET", "🚀")
    top_icon = config.get_emoji("TOP", "🔝")
    dot = config.get_emoji("DOT", "🔹")
    top_text = "\n".join([f"{dot} <code>{emoji}</code>: {count} marta" for emoji, count in stats["top_emojis"]])
    return (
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


async def get_runtime_health_snapshot() -> dict:
    uptime = time.time() - config.BOT_START_TIME
    try:
        process = psutil.Process(os.getpid())
        mem_mb = round(process.memory_info().rss / 1024 / 1024, 1)
        cpu_pct = process.cpu_percent(interval=0.1)
    except Exception:
        mem_mb = "?"
        cpu_pct = "?"

    temp_count = len(os.listdir(config.TEMP_DIR)) if os.path.exists(config.TEMP_DIR) else 0
    stats = await analytics_repository.get_global_stats()
    return {
        "latency_ms": None,
        "uptime": format_uptime(uptime),
        "python_version": platform.python_version(),
        "memory_mb": mem_mb,
        "cpu_percent": cpu_pct,
        "temp_count": temp_count,
        "stats": stats,
    }


def build_errors_text(errors: list[dict]) -> str:
    if not errors:
        check = config.get_emoji("CHECK", "✅")
        return f"{check} Xatolar ro'yxati bo'sh! Bot sog'lom ishlayapti."
    error_icon = config.get_emoji("ERROR", "❌")
    lines = [f"{error_icon} <b>Oxirgi {len(errors)} ta xato:</b>\n"]
    for index, err in enumerate(errors, 1):
        lines.append(
            f"<b>{index}.</b> 🕐 {err['time']}\n"
            f"   📍 {err['module']}.{err['function']}:{err['line']}\n"
            f"   💬 <code>{err['message'][:200]}</code>\n"
        )
    return "\n".join(lines)


def get_recent_error_payload(count: int = 10) -> list[dict]:
    return get_recent_errors(count)


def build_ping_text(snapshot: dict, latency: int) -> str:
    stats = snapshot["stats"]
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
    return (
        f"{rocket} <b>Bot Health Check</b>\n\n"
        f"{check} <b>Holat:</b> Ishlayapti\n"
        f"{latency_icon} <b>Latency:</b> {latency}ms\n"
        f"{uptime_icon} <b>Uptime:</b> {snapshot['uptime']}\n"
        f"{python_icon} <b>Python:</b> {snapshot['python_version']}\n"
        f"{ram_icon} <b>RAM:</b> {snapshot['memory_mb']} MB\n"
        f"{cpu_icon} <b>CPU:</b> {snapshot['cpu_percent']}%\n"
        f"{temp_icon} <b>Temp fayllar:</b> {snapshot['temp_count']}\n"
        f"{user_icon} <b>Foydalanuvchilar:</b> {stats['user_count']}\n"
        f"{stats_icon} <b>Kesh Hit:</b> {stats['cache_hits']} / <b>Miss:</b> {stats['cache_misses']}"
    )


def parse_broadcast_text(text: str | None) -> str:
    return (text or "").replace("/broadcast", "").strip()


def build_broadcast_prompt(total_users: int) -> str:
    wait = config.get_emoji("WAIT", "⏳")
    return f"{wait} Xabar yuborilmoqda... (0/{total_users})"


def build_broadcast_result(success_count: int, failed_count: int, total_users: int) -> str:
    check = config.get_emoji("CHECK", "✅")
    return (
        f"{check} Xabar yuborildi!\n"
        f"✅ Muvaffaqiyatli: {success_count}\n"
        f"❌ Xatolik: {failed_count}\n"
        f"📊 Jami: {total_users}"
    )


def build_admin_error(message: str) -> str:
    error = config.get_emoji("ERROR", "❌")
    return f"{error} {message}"


def parse_give_premium(text: str | None) -> dict:
    valid_str = "/".join(str(m) for m in VALID_MONTHS)
    args = (text or "").split()[1:]
    if len(args) < 2:
        return {
            "ok": False,
            "text": (
                f"❌ Foydalanish: <code>/givepremium &lt;user_id&gt; &lt;months&gt;</code>\n"
                f"Oylar: <b>{valid_str}</b>\n"
                f"Misol: <code>/givepremium 123456789 3</code>"
            ),
        }
    try:
        uid = int(args[0])
        months = int(args[1])
    except ValueError:
        return {"ok": False, "text": "❌ user_id va months butun son bo'lishi kerak."}
    if months not in VALID_MONTHS:
        return {"ok": False, "text": f"❌ Noto'g'ri muddat. Ruxsat etilgan oylar: <b>{valid_str}</b>"}
    return {"ok": True, "user_id": uid, "months": months, "days": MONTHS_MAP[months]}


async def grant_premium_from_command(text: str | None) -> dict:
    parsed = parse_give_premium(text)
    if not parsed["ok"]:
        return parsed
    await premium_repository.activate_premium(parsed["user_id"], parsed["days"], stars=0, charge_id="admin_gift")
    return {
        **parsed,
        "text": (
            f"✅ User <code>{parsed['user_id']}</code> ga <b>{parsed['months']} oylik</b> "
            f"({parsed['days']} kun) Premium berildi."
        ),
    }


def generate_promo_code() -> str:
    chars = string.ascii_uppercase + string.digits
    return "TEZ-" + "".join(random.choices(chars, k=6))


def parse_gen_promo(text: str | None) -> dict:
    valid_str = "/".join(str(m) for m in VALID_MONTHS)
    args = (text or "").split()[1:]
    if not args:
        return {
            "ok": False,
            "text": (
                "❌ Foydalanish: <code>/genpromo &lt;months&gt; [max_uses] [valid_days]</code>\n"
                f"Oylar: <b>{valid_str}</b>\n"
                "Misol: <code>/genpromo 1 10 30</code> → 10 ta foydalanuvchi, 30 kun amal qiladi"
            ),
        }
    try:
        months = int(args[0])
        max_uses = int(args[1]) if len(args) > 1 else 1
        valid_days = int(args[2]) if len(args) > 2 else None
    except ValueError:
        return {"ok": False, "text": "❌ Barcha parametrlar butun son bo'lishi kerak."}
    if months not in VALID_MONTHS:
        return {"ok": False, "text": f"❌ Noto'g'ri muddat. Ruxsat etilgan oylar: <b>{valid_str}</b>"}
    return {
        "ok": True,
        "months": months,
        "max_uses": max_uses,
        "valid_days": valid_days,
    }


async def create_promo_from_command(text: str | None, created_by: int) -> dict:
    parsed = parse_gen_promo(text)
    if not parsed["ok"]:
        return parsed
    code = generate_promo_code()
    await premium_repository.create_promo_code(code, parsed["months"], parsed["max_uses"], parsed["valid_days"], created_by)
    expire_info = f"{parsed['valid_days']} kun" if parsed["valid_days"] else "muddatsiz"
    return {
        **parsed,
        "code": code,
        "text": (
            "✅ Promo kod yaratildi!\n\n"
            f"🔑 Kod: <code>{code}</code>\n"
            f"💎 Muddat: <b>{parsed['months']} oy</b>\n"
            f"👥 Max foydalanish: <b>{parsed['max_uses']}</b>\n"
            f"⏳ Amal qilish muddati: <b>{expire_info}</b>"
        ),
    }


async def list_promos_view() -> str:
    promos = await premium_repository.get_active_promos()
    if not promos:
        return "📋 Promo kodlar yo'q."
    lines = ["📋 <b>Promo kodlar:</b>\n"]
    for promo in promos:
        status = "✅" if promo["is_active"] else "❌"
        exp = promo["expires_at"].strftime("%d.%m.%Y") if promo["expires_at"] else "∞"
        lines.append(
            f"{status} <code>{promo['code']}</code> — {promo['months']} oy — "
            f"{promo['used_count']}/{promo['max_uses']} — до {exp}"
        )
    return "\n".join(lines)


async def deactivate_promo_from_command(text: str | None) -> dict:
    args = (text or "").split()[1:]
    if not args:
        return {"ok": False, "text": "❌ Foydalanish: <code>/delpromo &lt;CODE&gt;</code>"}
    code = args[0].strip().upper()
    ok = await premium_repository.deactivate_promo(code)
    return {
        "ok": ok,
        "code": code,
        "text": (
            f"✅ Promo kod <code>{code}</code> o'chirildi."
            if ok
            else f"❌ Promo kod <code>{code}</code> topilmadi."
        ),
    }


async def revoke_premium_from_command(text: str | None) -> dict:
    args = (text or "").split()[1:]
    if not args:
        return {"ok": False, "text": "❌ Foydalanish: <code>/revokepremium &lt;user_id&gt;</code>"}
    try:
        uid = int(args[0])
    except ValueError:
        return {"ok": False, "text": "❌ user_id butun son bo'lishi kerak."}
    await premium_repository.revoke_premium(uid)
    return {"ok": True, "user_id": uid, "text": f"✅ User <code>{uid}</code> premiumdan chiqarildi."}
