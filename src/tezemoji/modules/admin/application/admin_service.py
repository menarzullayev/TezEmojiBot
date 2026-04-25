from __future__ import annotations

import os
import platform
import random
import string
import time
from datetime import datetime
from typing import cast

import psutil
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, InputFile, MessageEntity
from loguru import logger

from tezemoji.config import settings as config
from tezemoji.infrastructure.db.repositories import (
    analytics_repository,
    audit_repository,
    premium_repository,
    user_repository,
)
from tezemoji.infrastructure.observability.logger import get_recent_errors
from tezemoji.modules.premium.application.limits import MONTHS_MAP, VALID_MONTHS
from tezemoji.modules.shared import texts
from tezemoji.modules.shared.texts import apply_premium_emojis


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
    top_text = "\n".join(
        [f"🔹 <code>{emoji}</code>: {count} marta" for emoji, count in stats["top_emojis"]]
    )
    return apply_premium_emojis(
        f"📊 <b>Bot Statistikasi</b>\n\n"
        f"👤 Foydalanuvchilar: <code>{stats['user_count']}</code>\n"
        f"🚀 Jami urinishlar: <code>{stats['total_uses']}</code>\n\n"
        f"⚡ <b>Kesh Tizimi:</b>\n"
        f"🎯 Hit Rate: <code>{stats['hit_rate']:.1f}%</code>\n"
        f"📂 Keshda: <code>{stats['cached_count']}</code> ta fayl\n\n"
        f"🔝 <b>Top Emojilar:</b>\n"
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
        return apply_premium_emojis("✅ Xatolar ro'yxati bo'sh! Bot sog'lom ishlayapti.")
    lines = [apply_premium_emojis(f"❌ <b>Oxirgi {len(errors)} ta xato:</b>\n")]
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
    return apply_premium_emojis(
        f"🚀 <b>Bot Health Check</b>\n\n"
        f"✅ <b>Holat:</b> Ishlayapti\n"
        f"🏓 <b>Latency:</b> {latency}ms\n"
        f"⏱ <b>Uptime:</b> {snapshot['uptime']}\n"
        f"🐍 <b>Python:</b> {snapshot['python_version']}\n"
        f"💾 <b>RAM:</b> {snapshot['memory_mb']} MB\n"
        f"⚡ <b>CPU:</b> {snapshot['cpu_percent']}%\n"
        f"📂 <b>Temp fayllar:</b> {snapshot['temp_count']}\n"
        f"👥 <b>Foydalanuvchilar:</b> {stats['user_count']}\n"
        f"📊 <b>Kesh Hit:</b> {stats['cache_hits']} / <b>Miss:</b> {stats['cache_misses']}"
    )


def parse_broadcast_text(text: str | None) -> str:
    return (text or "").replace("/broadcast", "").strip()


def build_broadcast_prompt(total_users: int) -> str:
    return apply_premium_emojis(f"⏳ Xabar yuborilmoqda... (0/{total_users})")


def build_broadcast_result(success_count: int, failed_count: int, total_users: int) -> str:
    return apply_premium_emojis(
        f"✅ Xabar yuborildi!\n"
        f"✅ Muvaffaqiyatli: {success_count}\n"
        f"❌ Xatolik: {failed_count}\n"
        f"📊 Jami: {total_users}"
    )


def build_admin_error(message: str) -> str:
    return apply_premium_emojis(f"❌ {message}")


def parse_give_premium(text: str | None) -> dict:
    valid_str = "/".join(str(m) for m in VALID_MONTHS)
    args = (text or "").split()[1:]
    if len(args) < 2:
        return {
            "ok": False,
            "text": apply_premium_emojis(
                f"❌ Foydalanish: <code>/givepremium &lt;user_id&gt; &lt;months&gt;</code>\n"
                f"Oylar: <b>{valid_str}</b>\n"
                f"Misol: <code>/givepremium 123456789 3</code>"
            ),
        }
    try:
        uid = int(args[0])
        months = int(args[1])
    except ValueError:
        return {"ok": False, "text": apply_premium_emojis("❌ user_id va months butun son bo'lishi kerak.")}
    if months not in VALID_MONTHS:
        return {"ok": False, "text": apply_premium_emojis(f"❌ Noto'g'ri muddat. Ruxsat etilgan oylar: <b>{valid_str}</b>")}
    return {"ok": True, "user_id": uid, "months": months, "days": MONTHS_MAP[months]}


async def grant_premium_from_command(text: str | None, admin_id: int = 0) -> dict:
    parsed = parse_give_premium(text)
    if not parsed["ok"]:
        return parsed
    await premium_repository.activate_premium(parsed["user_id"], parsed["days"], stars=0, charge_id="admin_gift")
    await audit_repository.log_action(
        actor_id=admin_id,
        action="activate_premium",
        target_type="user",
        target_id=str(parsed["user_id"]),
        new_value={"months": parsed["months"], "days": parsed["days"], "source": "admin_gift"},
    )
    return {
        **parsed,
        "text": apply_premium_emojis(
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
            "text": apply_premium_emojis(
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
        return {"ok": False, "text": apply_premium_emojis("❌ Barcha parametrlar butun son bo'lishi kerak.")}
    if months not in VALID_MONTHS:
        return {"ok": False, "text": apply_premium_emojis(f"❌ Noto'g'ri muddat. Ruxsat etilgan oylar: <b>{valid_str}</b>")}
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
    await audit_repository.log_action(
        actor_id=created_by,
        action="create_promo",
        target_type="promo_code",
        target_id=code,
        new_value={"months": parsed["months"], "max_uses": parsed["max_uses"], "valid_days": parsed["valid_days"]},
    )
    expire_info = f"{parsed['valid_days']} kun" if parsed["valid_days"] else "muddatsiz"
    return {
        **parsed,
        "code": code,
        "text": apply_premium_emojis(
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
        return apply_premium_emojis("📋 Promo kodlar yo'q.")
    lines = ["📋 <b>Promo kodlar:</b>\n"]
    for promo in promos:
        status = "✅" if promo["is_active"] else "❌"
        exp = promo["expires_at"].strftime("%d.%m.%Y") if promo["expires_at"] else "∞"
        lines.append(
            f"{status} <code>{promo['code']}</code> — {promo['months']} oy — "
            f"{promo['used_count']}/{promo['max_uses']} — до {exp}"
        )
    return apply_premium_emojis("\n".join(lines))


async def deactivate_promo_from_command(text: str | None, admin_id: int = 0) -> dict:
    args = (text or "").split()[1:]
    if not args:
        return {"ok": False, "text": apply_premium_emojis("❌ Foydalanish: <code>/delpromo &lt;CODE&gt;</code>")}
    code = args[0].strip().upper()
    ok = await premium_repository.deactivate_promo(code)
    if ok:
        await audit_repository.log_action(
            actor_id=admin_id,
            action="deactivate_promo",
            target_type="promo_code",
            target_id=code,
        )
    return {
        "ok": ok,
        "code": code,
        "text": apply_premium_emojis(
            f"✅ Promo kod <code>{code}</code> o'chirildi."
            if ok
            else f"❌ Promo kod <code>{code}</code> topilmadi."
        ),
    }


async def revoke_premium_from_command(text: str | None, admin_id: int = 0) -> dict:
    args = (text or "").split()[1:]
    if not args:
        return {"ok": False, "text": apply_premium_emojis("❌ Foydalanish: <code>/revokepremium &lt;user_id&gt;</code>")}
    try:
        uid = int(args[0])
    except ValueError:
        return {"ok": False, "text": apply_premium_emojis("❌ user_id butun son bo'lishi kerak.")}
    await premium_repository.revoke_premium(uid)
    await audit_repository.log_action(
        actor_id=admin_id,
        action="revoke_premium",
        target_type="user",
        target_id=str(uid),
    )
    return {"ok": True, "user_id": uid, "text": apply_premium_emojis(f"✅ User <code>{uid}</code> premiumdan chiqarildi.")}


# ─── Ban / Unban ─────────────────────────────────────────────────────────────

async def ban_user_from_command(text: str | None, admin_id: int) -> dict:
    parts = (text or "").split(None, 2)
    if len(parts) < 2:
        return {"ok": False, "text": apply_premium_emojis("❌ Foydalanish: <code>/ban &lt;user_id&gt; [sabab]</code>")}
    try:
        uid = int(parts[1])
    except ValueError:
        return {"ok": False, "text": apply_premium_emojis("❌ user_id butun son bo'lishi kerak.")}
    if is_admin(uid):
        return {"ok": False, "text": apply_premium_emojis("❌ Admin foydalanuvchini bloklash mumkin emas.")}
    reason = parts[2].strip() if len(parts) > 2 else "Admin tomonidan bloklandi"
    ok = await user_repository.ban_user(uid, reason, admin_id)
    if not ok:
        return {"ok": False, "user_id": uid, "text": apply_premium_emojis(f"❌ User <code>{uid}</code> topilmadi yoki allaqachon bloklangan.")}
    await audit_repository.log_action(
        actor_id=admin_id,
        action="ban_user",
        target_type="user",
        target_id=str(uid),
        new_value={"reason": reason},
    )
    return {"ok": True, "user_id": uid, "text": apply_premium_emojis(f"🚫 User <code>{uid}</code> bloklandi.\n📝 Sabab: {reason}")}


async def unban_user_from_command(text: str | None, admin_id: int = 0) -> dict:
    args = (text or "").split()[1:]
    if not args:
        return {"ok": False, "text": apply_premium_emojis("❌ Foydalanish: <code>/unban &lt;user_id&gt;</code>")}
    try:
        uid = int(args[0])
    except ValueError:
        return {"ok": False, "text": apply_premium_emojis("❌ user_id butun son bo'lishi kerak.")}
    ok = await user_repository.unban_user(uid)
    if not ok:
        return {"ok": False, "user_id": uid, "text": apply_premium_emojis(f"❌ User <code>{uid}</code> topilmadi yoki bloklangan emas.")}
    await audit_repository.log_action(
        actor_id=admin_id,
        action="unban_user",
        target_type="user",
        target_id=str(uid),
    )
    return {"ok": True, "user_id": uid, "text": apply_premium_emojis(f"✅ User <code>{uid}</code> blokdan chiqarildi.")}


async def get_user_profile_view(text: str | None) -> dict:
    args = (text or "").split()[1:]
    if not args:
        return {"ok": False, "text": apply_premium_emojis("❌ Foydalanish: <code>/user &lt;user_id&gt;</code>")}
    try:
        uid = int(args[0])
    except ValueError:
        return {"ok": False, "text": apply_premium_emojis("❌ user_id butun son bo'lishi kerak.")}
    profile = await user_repository.get_full_user_profile(uid)
    if not profile:
        return {"ok": False, "user_id": uid, "text": apply_premium_emojis(f"❌ User <code>{uid}</code> topilmadi.")}
    return {"ok": True, "user_id": uid, "text": build_user_profile_text(profile)}


def build_user_profile_text(profile: dict) -> str:
    ban_status = "🚫 Bloklangan" if profile.get("is_banned") else "✅ Faol"
    premium_status = "💎 Premium" if profile.get("is_premium") else "🆓 Bepul"
    joined = profile.get("joined_at")
    joined_str = joined.strftime("%d.%m.%Y") if joined else "?"
    ban_line = ""
    if profile.get("is_banned") and profile.get("ban_reason"):
        ban_line = f"\n📝 Sabab: {profile['ban_reason']}"
    return apply_premium_emojis(
        f"👤 <b>User profili:</b>\n\n"
        f"🆔 ID: <code>{profile['user_id']}</code>\n"
        f"👤 Ism: {profile.get('first_name') or '?'}\n"
        f"🔖 Username: @{profile.get('username') or '?'}\n"
        f"📅 Qo'shilgan: {joined_str}\n"
        f"📥 Jami yuklamalar: <code>{profile.get('total_downloads', 0)}</code>\n"
        f"👥 Referallar: <code>{profile.get('referral_count', 0)}</code>\n"
        f"💎 Obuna: {premium_status}\n"
        f"🚦 Holat: {ban_status}{ban_line}"
    )


# ─── Enhanced Server Health ───────────────────────────────────────────────────

async def get_enhanced_health_snapshot() -> dict:
    base = await get_runtime_health_snapshot()

    try:
        disk = psutil.disk_usage("/")
        disk_used_gb = round(disk.used / 1024**3, 1)
        disk_total_gb = round(disk.total / 1024**3, 1)
        disk_pct = disk.percent
    except Exception:
        disk_used_gb = disk_total_gb = disk_pct = "?"

    try:
        _t0 = time.monotonic()
        await config.redis_client.ping()
        redis_ms: int | str = round((time.monotonic() - _t0) * 1000)
        redis_ok = True
    except Exception:
        redis_ms = "?"
        redis_ok = False

    return {
        **base,
        "disk_used_gb": disk_used_gb,
        "disk_total_gb": disk_total_gb,
        "disk_pct": disk_pct,
        "redis_ok": redis_ok,
        "redis_ms": redis_ms,
    }


def build_server_health_text(snapshot: dict) -> str:
    redis_icon = "✅" if snapshot.get("redis_ok") else "❌"
    stats = snapshot.get("stats", {})
    return apply_premium_emojis(
        f"🖥 <b>Server Health</b>\n\n"
        f"⏱ Uptime: <b>{snapshot['uptime']}</b>\n"
        f"🐍 Python: <b>{snapshot['python_version']}</b>\n"
        f"💾 RAM: <b>{snapshot['memory_mb']} MB</b>\n"
        f"⚡ CPU: <b>{snapshot['cpu_percent']}%</b>\n"
        f"💿 Disk: <b>{snapshot['disk_used_gb']} / {snapshot['disk_total_gb']} GB ({snapshot['disk_pct']}%)</b>\n"
        f"{redis_icon} Redis: <b>{snapshot['redis_ms']}ms</b>\n"
        f"📂 Temp fayllar: <b>{snapshot['temp_count']}</b>\n"
        f"👥 Foydalanuvchilar: <b>{stats.get('user_count', '?')}</b>"
    )


# ─── Broadcast Pro ────────────────────────────────────────────────────────────

async def execute_broadcast(bot: Bot, payload: dict, user_ids: list[int]) -> dict:
    success = 0
    failed = 0
    btype = payload.get("type", "text")
    text = payload.get("text", "")
    file_id = payload.get("file_id")
    raw_entities = payload.get("entities", [])
    buttons = payload.get("buttons", [])

    kb = build_broadcast_keyboard(buttons)
    entities = [MessageEntity(**e) for e in raw_entities] if raw_entities else None

    for uid in user_ids:
        try:
            if btype == "text":
                await bot.send_message(uid, text, entities=entities, reply_markup=kb)
            elif btype == "photo":
                if not file_id:
                    raise ValueError("photo broadcast payload is missing file_id")
                await bot.send_photo(
                    uid, cast(str | InputFile, file_id), caption=text or None,
                    caption_entities=entities or None, reply_markup=kb,
                )
            elif btype == "video":
                if not file_id:
                    raise ValueError("video broadcast payload is missing file_id")
                await bot.send_video(
                    uid, cast(str | InputFile, file_id), caption=text or None,
                    caption_entities=entities or None, reply_markup=kb,
                )
            success += 1
        except Exception:
            failed += 1

    return {"success": success, "failed": failed, "total": len(user_ids)}


def pre_process_broadcast_payloads(payloads_by_lang: dict[str, dict]) -> dict[str, dict]:
    """Pre-build keyboards and entities for each payload to optimize processing."""
    processed = {}
    for lang, payload in payloads_by_lang.items():
        kb = build_broadcast_keyboard(payload.get("buttons", []))
        raw_entities = payload.get("entities", [])
        entities = [MessageEntity(**e) for e in raw_entities] if raw_entities else None
        processed[lang] = {
            "type": payload.get("type", "text"),
            "text": payload.get("text", ""),
            "file_id": payload.get("file_id"),
            "entities": entities,
            "kb": kb
        }
    return processed


async def start_background_segmented_broadcast(payloads_by_lang: dict[str, dict], grouped_users: dict[str, list[int]], admin_id: int) -> str:
    """Dispatches the segmented broadcast to Celery and returns the task ID."""
    from tezemoji.runtime.tasks import execute_segmented_broadcast_task
    task = execute_segmented_broadcast_task.delay(payloads_by_lang, grouped_users, admin_id)
    return task.id


def build_live_broadcast_progress_text(progress: dict) -> str:
    """Format the real-time progress message for admins."""
    percent = progress.get("percent", 0)
    bar = texts.get_progress_bar(percent)
    status_icon = "🟢" if progress.get("status") == "running" else "✅"
    if progress.get("status") == "failed":
        status_icon = "❌"
        
    return apply_premium_emojis(
        f"{status_icon} <b>Broadcast Pro: Live Progress</b>\n\n"
        f"📊 Holat: <code>{progress.get('status', 'starting').upper()}</code>\n"
        f"📈 Progress: <code>{percent}%</code>\n"
        f"{bar}\n\n"
        f"✅ Muvaffaqiyatli: <code>{progress.get('success', 0)}</code>\n"
        f"❌ Xatolik: <code>{progress.get('failed', 0)}</code>\n"
        f"👥 Jami: <code>{progress.get('total', 0)}</code>"
    )


async def execute_segmented_broadcast(bot: Bot, payloads_by_lang: dict[str, dict], grouped_users: dict[str, list[int]]) -> dict:

    success = 0
    failed = 0
    total = 0
    
    # Pre-build keyboards and entities for each payload to optimize
    processed_payloads = {}
    for lang, payload in payloads_by_lang.items():
        kb = build_broadcast_keyboard(payload.get("buttons", []))
        raw_entities = payload.get("entities", [])
        entities = [MessageEntity(**e) for e in raw_entities] if raw_entities else None
        processed_payloads[lang] = {
            "type": payload.get("type", "text"),
            "text": payload.get("text", ""),
            "file_id": payload.get("file_id"),
            "entities": entities,
            "kb": kb
        }
        
    fallback_lang = "uz"

    for lang, user_ids in grouped_users.items():
        p: dict | None = None
        # Select payload: match lang, or fallback
        if lang in processed_payloads:
            p = processed_payloads[lang]
        elif fallback_lang in processed_payloads:
            p = processed_payloads[fallback_lang]
        else:
            # If no fallback available, use the first available payload
            p = next(iter(processed_payloads.values())) if processed_payloads else None
            
        if not p:
            continue
            
        btype = p["type"]
        text = p["text"]
        file_id = p["file_id"]
        entities = p["entities"]
        kb = p["kb"]
        
        total += len(user_ids)

        for uid in user_ids:
            try:
                if btype == "text":
                    await bot.send_message(uid, text, entities=entities, reply_markup=kb)
                elif btype == "photo":
                    if not file_id:
                        raise ValueError("photo broadcast payload is missing file_id")
                    await bot.send_photo(
                        uid, cast(str | InputFile, file_id), caption=text or None,
                        caption_entities=entities or None, reply_markup=kb,
                    )
                elif btype == "video":
                    if not file_id:
                        raise ValueError("video broadcast payload is missing file_id")
                    await bot.send_video(
                        uid, cast(str | InputFile, file_id), caption=text or None,
                        caption_entities=entities or None, reply_markup=kb,
                    )
                success += 1
            except Exception:
                failed += 1

    return {"success": success, "failed": failed, "total": total}


def build_broadcast_keyboard(buttons: list[dict]) -> InlineKeyboardMarkup | None:
    if not buttons:
        return None
    rows = [[InlineKeyboardButton(text=b["text"], url=b["url"])] for b in buttons]
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ─── Scheduled Broadcast ─────────────────────────────────────────────────────

# ─── Ad System ───────────────────────────────────────────────────────────────

async def set_ad_from_message(message) -> dict:
    """Store a Telegram message as the ad payload. Returns status dict."""
    from tezemoji.infrastructure.db.repositories import ad_repository

    payload = _message_to_ad_payload(message)
    if payload is None:
        return {"ok": False, "text": apply_premium_emojis("❌ Qo'llab-quvvatlanmaydigan xabar turi. Matn, rasm, video yoki GIF yuboring.")}

    await ad_repository.set_ad_payload(payload)
    interval = await ad_repository.get_ad_interval()
    return {"ok": True, "interval": interval}


async def remove_ad() -> None:
    from tezemoji.infrastructure.db.repositories import ad_repository
    await ad_repository.set_ad_payload(None)


async def set_ad_interval(interval: int) -> dict:
    from tezemoji.infrastructure.db.repositories import ad_repository
    if interval < 1:
        return {"ok": False, "text": apply_premium_emojis("❌ Oraliq kamida 1 bo'lishi kerak.")}
    await ad_repository.set_ad_interval(interval)
    return {"ok": True, "interval": interval}


def _message_to_ad_payload(message) -> dict | None:
    """Convert an aiogram Message to a storable ad payload dict."""

    def _ents(ents) -> list[dict]:
        if not ents:
            return []
        result = []
        for e in ents:
            d = e.model_dump(exclude_none=True)
            result.append(d)
        return result

    if message.text:
        return {
            "type": "text",
            "text": message.text,
            "file_id": None,
            "entities": _ents(message.entities),
            "buttons": [],
        }
    if message.photo:
        return {
            "type": "photo",
            "text": message.caption or "",
            "file_id": message.photo[-1].file_id,
            "entities": _ents(message.caption_entities),
            "buttons": [],
        }
    if message.video:
        return {
            "type": "video",
            "text": message.caption or "",
            "file_id": message.video.file_id,
            "entities": _ents(message.caption_entities),
            "buttons": [],
        }
    if message.animation:
        return {
            "type": "animation",
            "text": message.caption or "",
            "file_id": message.animation.file_id,
            "entities": _ents(message.caption_entities),
            "buttons": [],
        }
    return None


async def send_ad_to_user(bot, user_id: int) -> bool:
    """Send the current ad to a single user. Returns True on success."""
    from tezemoji.infrastructure.db.repositories import ad_repository

    payload = await ad_repository.get_ad_payload()
    if not payload:
        return False
    try:
        await _deliver_ad(bot, user_id, payload)
        return True
    except Exception as exc:
        logger.warning("Ad send failed for {}: {}", user_id, exc)
        return False


async def _deliver_ad(bot, chat_id: int, payload: dict) -> None:
    from aiogram.types import MessageEntity

    kbd = build_broadcast_keyboard(payload.get("buttons", []))
    entities = [MessageEntity(**e) for e in payload.get("entities", [])] or None

    msg_type = payload.get("type", "text")
    caption = payload.get("text") or ""
    file_id = payload.get("file_id")

    if msg_type == "text":
        await bot.send_message(chat_id, payload["text"], entities=entities, reply_markup=kbd)
    elif msg_type == "photo":
        await bot.send_photo(chat_id, file_id, caption=caption, caption_entities=entities, reply_markup=kbd)
    elif msg_type == "video":
        await bot.send_video(chat_id, file_id, caption=caption, caption_entities=entities, reply_markup=kbd)
    elif msg_type == "animation":
        await bot.send_animation(chat_id, file_id, caption=caption, caption_entities=entities, reply_markup=kbd)


def parse_schedbroadcast_args(text: str | None) -> dict:
    args = (text or "").split()
    if len(args) < 3:
        return {
            "ok": False,
            "text": (
                "❌ Foydalanish: <code>/schedbroadcast &lt;YYYY-MM-DD&gt; &lt;HH:MM&gt;</code>\n"
                "Misol: <code>/schedbroadcast 2026-04-21 18:00</code>"
            ),
        }
    try:
        scheduled_at = datetime.strptime(f"{args[1]} {args[2]}", "%Y-%m-%d %H:%M")
    except ValueError:
        return {
            "ok": False,
            "text": apply_premium_emojis("❌ Noto'g'ri sana/vaqt formati. Misol: <code>/schedbroadcast 2026-04-21 18:00</code>"),
        }
    return {"ok": True, "scheduled_at": scheduled_at}
