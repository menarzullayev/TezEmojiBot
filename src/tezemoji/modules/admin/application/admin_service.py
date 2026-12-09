from __future__ import annotations

import os
import platform
import random
import string
import time
from datetime import datetime
from typing import Any, cast

import psutil
from aiogram import Bot
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputFile,
    Message,
    MessageEntity,
)

from tezemoji.config import settings as config
from tezemoji.domain.interfaces import (
    IAnalyticsRepository,
    IAuditRepository,
    IPremiumRepository,
    IUserRepository,
)
from tezemoji.infrastructure.observability.logger import get_recent_errors
from tezemoji.modules.premium.application.limits import MONTHS_MAP, VALID_MONTHS
from tezemoji.modules.shared import texts
from tezemoji.modules.shared.texts import apply_premium_emojis


class AdminService:
    def __init__(
        self,
        analytics_repo: IAnalyticsRepository,
        audit_repo: IAuditRepository,
        premium_repo: IPremiumRepository,
        user_repo: IUserRepository,
    ) -> None:
        self._analytics_repo = analytics_repo
        self._audit_repo = audit_repo
        self._premium_repo = premium_repo
        self._user_repo = user_repo

    def is_admin(self, user_id: int) -> bool:
        return user_id in config.ADMIN_IDS

    def format_uptime(self, seconds: float) -> str:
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

    async def get_admin_dashboard(self) -> dict[str, Any]:
        stats = await self._analytics_repo.get_global_stats()
        total_cache_events = stats["cache_hits"] + stats["cache_misses"]
        stats["hit_rate"] = (
            (stats["cache_hits"] / total_cache_events * 100) if total_cache_events > 0 else 0
        )
        return stats

    def build_admin_dashboard_text(self, stats: dict[str, Any]) -> str:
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

    async def get_runtime_health_snapshot(self) -> dict[str, Any]:
        uptime = time.time() - config.BOT_START_TIME
        try:
            process = psutil.Process(os.getpid())
            mem_mb = round(process.memory_info().rss / 1024 / 1024, 1)
            cpu_pct = process.cpu_percent(interval=0.1)
        except Exception:
            mem_mb = "?"
            cpu_pct = "?"

        temp_count = len(os.listdir(config.TEMP_DIR)) if os.path.exists(config.TEMP_DIR) else 0
        stats = await self._analytics_repo.get_global_stats()
        return {
            "latency_ms": None,
            "uptime": self.format_uptime(uptime),
            "python_version": platform.python_version(),
            "memory_mb": mem_mb,
            "cpu_percent": cpu_pct,
            "temp_count": temp_count,
            "stats": stats,
        }

    def build_errors_text(self, errors: list[dict[str, Any]]) -> str:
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

    def get_recent_error_payload(self, count: int = 10) -> list[dict[str, Any]]:
        return get_recent_errors(count)

    def build_ping_text(self, snapshot: dict[str, Any], latency: int) -> str:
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

    def parse_broadcast_text(self, text: str | None) -> str:
        return (text or "").replace("/broadcast", "").strip()

    def build_broadcast_prompt(self, total_users: int) -> str:
        return apply_premium_emojis(f"⏳ Xabar yuborilmoqda... (0/{total_users})")

    def build_broadcast_result(
        self, success_count: int, failed_count: int, total_users: int
    ) -> str:
        return apply_premium_emojis(
            f"✅ Xabar yuborildi!\n"
            f"✅ Muvaffaqiyatli: {success_count}\n"
            f"❌ Xatolik: {failed_count}\n"
            f"📊 Jami: {total_users}"
        )

    def parse_give_premium(self, text: str | None) -> dict[str, Any]:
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
            return {
                "ok": False,
                "text": apply_premium_emojis("❌ user_id va months butun son bo'lishi kerak."),
            }
        if months not in VALID_MONTHS:
            return {
                "ok": False,
                "text": apply_premium_emojis(
                    f"❌ Noto'g'ri muddat. Ruxsat etilgan oylar: <b>{valid_str}</b>"
                ),
            }
        return {"ok": True, "user_id": uid, "months": months, "days": MONTHS_MAP[months]}

    async def grant_premium_from_command(
        self, text: str | None, admin_id: int = 0
    ) -> dict[str, Any]:
        parsed = self.parse_give_premium(text)
        if not parsed["ok"]:
            return parsed
        await self._premium_repo.activate_premium(
            parsed["user_id"], parsed["days"], stars=0, charge_id="admin_gift"
        )
        await self._audit_repo.log_action(
            actor_id=admin_id,
            action="activate_premium",
            target_type="user",
            target_id=str(parsed["user_id"]),
            new_value={"months": parsed["months"], "days": parsed["days"], "source": "admin_gift"},
        )
        return {
            **parsed,
            "text": apply_premium_emojis(
                f"✅ User <code>{parsed['user_id']}</code> ga <b>{parsed['months']} oylik</b> ({parsed['days']} kun) Premium berildi."
            ),
        }

    def generate_promo_code(self) -> str:
        chars = string.ascii_uppercase + string.digits
        return "TEZ-" + "".join(random.choices(chars, k=6))

    def parse_gen_promo(self, text: str | None) -> dict[str, Any]:
        valid_str = "/".join(str(m) for m in VALID_MONTHS)
        args = (text or "").split()[1:]
        if not args:
            return {
                "ok": False,
                "text": apply_premium_emojis(
                    "❌ Foydalanish: <code>/genpromo &lt;months&gt; [max_uses] [valid_days]</code>\n"
                    f"Oylar: <b>{valid_str}</b>\n"
                    "Misol: <code>/genpromo 1 10 30</code>"
                ),
            }
        try:
            months, max_uses = int(args[0]), (int(args[1]) if len(args) > 1 else 1)
            valid_days = int(args[2]) if len(args) > 2 else None
        except ValueError:
            return {
                "ok": False,
                "text": apply_premium_emojis("❌ Barcha parametrlar butun son bo'lishi kerak."),
            }
        if months not in VALID_MONTHS:
            return {
                "ok": False,
                "text": apply_premium_emojis(
                    f"❌ Noto'g'ri muddat. Ruxsat etilgan oylar: <b>{valid_str}</b>"
                ),
            }
        return {"ok": True, "months": months, "max_uses": max_uses, "valid_days": valid_days}

    async def create_promo_from_command(self, text: str | None, created_by: int) -> dict[str, Any]:
        parsed = self.parse_gen_promo(text)
        if not parsed["ok"]:
            return parsed
        code = self.generate_promo_code()
        await self._premium_repo.create_promo_code(
            code, parsed["months"], parsed["max_uses"], parsed["valid_days"], created_by
        )
        await self._audit_repo.log_action(
            actor_id=created_by,
            action="create_promo",
            target_type="promo_code",
            target_id=code,
            new_value={"months": parsed["months"], "max_uses": parsed["max_uses"]},
        )
        expire_info = f"{parsed['valid_days']} kun" if parsed["valid_days"] else "muddatsiz"
        return {
            **parsed,
            "code": code,
            "text": apply_premium_emojis(
                f"✅ Promo kod yaratildi!\n\n🔑 Kod: <code>{code}</code>\n💎 Muddat: <b>{parsed['months']} oy</b>\n👥 Max foydalanish: <b>{parsed['max_uses']}</b>\n⏳ Amal qilish: <b>{expire_info}</b>"
            ),
        }

    async def list_promos_view(self) -> str:
        promos = await self._premium_repo.get_active_promos()
        if not promos:
            return apply_premium_emojis("📋 Promo kodlar yo'q.")
        lines = ["📋 <b>Promo kodlar:</b>\n"]
        for p in promos:
            status = "✅" if p["is_active"] else "❌"
            exp = p["expires_at"].strftime("%d.%m.%Y") if p["expires_at"] else "∞"
            lines.append(
                f"{status} <code>{p['code']}</code> — {p['months']} oy — {p['used_count']}/{p['max_uses']} — до {exp}"
            )
        return apply_premium_emojis("\n".join(lines))

    async def deactivate_promo_from_command(
        self, text: str | None, admin_id: int = 0
    ) -> dict[str, Any]:
        args = (text or "").split()[1:]
        if not args:
            return {
                "ok": False,
                "text": apply_premium_emojis("❌ Foydalanish: <code>/delpromo &lt;CODE&gt;</code>"),
            }
        code = args[0].strip().upper()
        ok = await self._premium_repo.deactivate_promo(code)
        if ok:
            await self._audit_repo.log_action(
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

    async def revoke_premium_from_command(
        self, text: str | None, admin_id: int = 0
    ) -> dict[str, Any]:
        args = (text or "").split()[1:]
        if not args:
            return {
                "ok": False,
                "text": apply_premium_emojis(
                    "❌ Foydalanish: <code>/revokepremium &lt;user_id&gt;</code>"
                ),
            }
        try:
            uid = int(args[0])
        except ValueError:
            return {
                "ok": False,
                "text": apply_premium_emojis("❌ user_id butun son bo'lishi kerak."),
            }
        await self._premium_repo.revoke_premium(uid)
        await self._audit_repo.log_action(
            actor_id=admin_id, action="revoke_premium", target_type="user", target_id=str(uid)
        )
        return {
            "ok": True,
            "user_id": uid,
            "text": apply_premium_emojis(f"✅ User <code>{uid}</code> premiumdan chiqarildi."),
        }

    async def ban_user_from_command(self, text: str | None, admin_id: int) -> dict[str, Any]:
        parts = (text or "").split(None, 2)
        if len(parts) < 2:
            return {
                "ok": False,
                "text": apply_premium_emojis(
                    "❌ Foydalanish: <code>/ban &lt;user_id&gt; [sabab]</code>"
                ),
            }
        try:
            uid = int(parts[1])
        except ValueError:
            return {
                "ok": False,
                "text": apply_premium_emojis("❌ user_id butun son bo'lishi kerak."),
            }
        if self.is_admin(uid):
            return {
                "ok": False,
                "text": apply_premium_emojis("❌ Admin foydalanuvchini bloklash mumkin emas."),
            }
        reason = parts[2].strip() if len(parts) > 2 else "Admin tomonidan bloklandi"
        ok = await self._user_repo.ban_user(uid, reason, admin_id)
        if not ok:
            return {
                "ok": False,
                "user_id": uid,
                "text": apply_premium_emojis(
                    f"❌ User <code>{uid}</code> topilmadi yoki allaqachon bloklangan."
                ),
            }
        await self._audit_repo.log_action(
            actor_id=admin_id,
            action="ban_user",
            target_type="user",
            target_id=str(uid),
            new_value={"reason": reason},
        )
        return {
            "ok": True,
            "user_id": uid,
            "text": apply_premium_emojis(
                f"🚫 User <code>{uid}</code> bloklandi.\n📝 Sabab: {reason}"
            ),
        }

    async def unban_user_from_command(self, text: str | None, admin_id: int = 0) -> dict[str, Any]:
        args = (text or "").split()[1:]
        if not args:
            return {
                "ok": False,
                "text": apply_premium_emojis("❌ Foydalanish: <code>/unban &lt;user_id&gt;</code>"),
            }
        try:
            uid = int(args[0])
        except ValueError:
            return {
                "ok": False,
                "text": apply_premium_emojis("❌ user_id butun son bo'lishi kerak."),
            }
        ok = await self._user_repo.unban_user(uid)
        if not ok:
            return {
                "ok": False,
                "user_id": uid,
                "text": apply_premium_emojis(
                    f"❌ User <code>{uid}</code> topilmadi yoki bloklangan emas."
                ),
            }
        await self._audit_repo.log_action(
            actor_id=admin_id, action="unban_user", target_type="user", target_id=str(uid)
        )
        return {
            "ok": True,
            "user_id": uid,
            "text": apply_premium_emojis(f"✅ User <code>{uid}</code> blokdan chiqarildi."),
        }

    async def get_user_profile_view(self, text: str | None) -> dict[str, Any]:
        args = (text or "").split()[1:]
        if not args:
            return {
                "ok": False,
                "text": apply_premium_emojis("❌ Foydalanish: <code>/user &lt;user_id&gt;</code>"),
            }
        try:
            uid = int(args[0])
        except ValueError:
            return {
                "ok": False,
                "text": apply_premium_emojis("❌ user_id butun son bo'lishi kerak."),
            }
        profile = await self._user_repo.get_full_user_profile(uid)
        if not profile:
            return {
                "ok": False,
                "user_id": uid,
                "text": apply_premium_emojis(f"❌ User <code>{uid}</code> topilmadi."),
            }
        return {"ok": True, "user_id": uid, "text": self.build_user_profile_text(profile)}

    def build_user_profile_text(self, profile: dict[str, Any]) -> str:
        ban_status = "🚫 Bloklangan" if profile.get("is_banned") else "✅ Faol"
        premium_status = "💎 Premium" if profile.get("is_premium") else "🆓 Bepul"
        joined = profile.get("joined_at")
        joined_str = joined.strftime("%d.%m.%Y") if joined else "?"
        ban_line = (
            f"\n📝 Sabab: {profile['ban_reason']}"
            if profile.get("is_banned") and profile.get("ban_reason")
            else ""
        )
        return apply_premium_emojis(
            f"👤 <b>User profili:</b>\n\n🆔 ID: <code>{profile['user_id']}</code>\n👤 Ism: {profile.get('first_name') or '?'}\n🔖 Username: @{profile.get('username') or '?'}\n📅 Qo'shilgan: {joined_str}\n📥 Jami yuklamalar: <code>{profile.get('total_downloads', 0)}</code>\n👥 Referallar: <code>{profile.get('referral_count', 0)}</code>\n💎 Obuna: {premium_status}\n🚦 Holat: {ban_status}{ban_line}"
        )

    async def get_enhanced_health_snapshot(self) -> dict[str, Any]:
        base = await self.get_runtime_health_snapshot()
        disk_used_gb: float | str
        disk_total_gb: float | str
        disk_pct: float | str
        try:
            disk = psutil.disk_usage("/")
            disk_used_gb, disk_total_gb, disk_pct = (
                round(disk.used / 1024**3, 1),
                round(disk.total / 1024**3, 1),
                disk.percent,
            )
        except Exception:
            disk_used_gb = disk_total_gb = disk_pct = "?"
        redis_ms: int | str
        redis_ok: bool
        try:
            _t0 = time.monotonic()
            await config.redis_client.ping()
            redis_ms, redis_ok = round((time.monotonic() - _t0) * 1000), True
        except Exception:
            redis_ms, redis_ok = "?", False
        return {
            **base,
            "disk_used_gb": disk_used_gb,
            "disk_total_gb": disk_total_gb,
            "disk_pct": disk_pct,
            "redis_ok": redis_ok,
            "redis_ms": redis_ms,
        }

    def build_server_health_text(self, snapshot: dict[str, Any]) -> str:
        redis_icon = "✅" if snapshot.get("redis_ok") else "❌"
        stats = snapshot.get("stats", {})
        return apply_premium_emojis(
            f"🖥 <b>Server Health</b>\n\n⏱ Uptime: <b>{snapshot['uptime']}</b>\n🐍 Python: <b>{snapshot['python_version']}</b>\n💾 RAM: <b>{snapshot['memory_mb']} MB</b>\n⚡ CPU: <b>{snapshot['cpu_percent']}%</b>\n💿 Disk: <b>{snapshot['disk_used_gb']} / {snapshot['disk_total_gb']} GB ({snapshot['disk_pct']}%)</b>\n{redis_icon} Redis: <b>{snapshot['redis_ms']}ms</b>\n📂 Temp fayllar: <b>{snapshot['temp_count']}</b>\n👥 Foydalanuvchilar: <b>{stats.get('user_count', '?')}</b>"
        )

    def pre_process_broadcast_payloads(
        self, payloads_by_lang: dict[str, dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {}
        for lang, payload in payloads_by_lang.items():
            raw_entities = payload.get("entities", [])
            buttons = payload.get("buttons", [])
            entities = [MessageEntity(**e) for e in raw_entities] if raw_entities else None
            kb = self.build_broadcast_keyboard(buttons)
            result[lang] = {**payload, "entities": entities, "kb": kb}
        return result

    async def execute_broadcast(
        self, bot: Bot, payload: dict[str, Any], user_ids: list[int]
    ) -> dict[str, Any]:
        import asyncio

        from aiogram.exceptions import TelegramRetryAfter

        success = failed = 0
        btype, text, file_id = (
            payload.get("type", "text"),
            payload.get("text", ""),
            payload.get("file_id"),
        )
        raw_entities, buttons = payload.get("entities", []), payload.get("buttons", [])
        kb = self.build_broadcast_keyboard(buttons)
        entities = [MessageEntity(**e) for e in raw_entities] if raw_entities else None

        for uid in user_ids:
            try:
                if btype == "text":
                    await bot.send_message(uid, text, entities=entities, reply_markup=kb)
                elif btype == "photo":
                    await bot.send_photo(
                        uid,
                        cast(str | InputFile, file_id),
                        caption=text or None,
                        caption_entities=entities or None,
                        reply_markup=kb,
                    )
                elif btype == "video":
                    await bot.send_video(
                        uid,
                        cast(str | InputFile, file_id),
                        caption=text or None,
                        caption_entities=entities or None,
                        reply_markup=kb,
                    )
                success += 1
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after)
                try:
                    if btype == "text":
                        await bot.send_message(uid, text, entities=entities, reply_markup=kb)
                    elif btype == "photo":
                        await bot.send_photo(
                            uid,
                            cast(str | InputFile, file_id),
                            caption=text or None,
                            caption_entities=entities or None,
                            reply_markup=kb,
                        )
                    elif btype == "video":
                        await bot.send_video(
                            uid,
                            cast(str | InputFile, file_id),
                            caption=text or None,
                            caption_entities=entities or None,
                            reply_markup=kb,
                        )
                    success += 1
                except Exception:
                    failed += 1
            except Exception:
                failed += 1

            # Rate limiting: max 20 msgs/sec
            await asyncio.sleep(0.05)

        return {"success": success, "failed": failed, "total": len(user_ids)}

    async def execute_segmented_broadcast(
        self,
        bot: Bot,
        payloads_by_lang: dict[str, dict[str, Any]],
        grouped_users: dict[str, list[int]],
    ) -> dict[str, Any]:
        total_success = total_failed = total_count = 0
        for lang, user_ids in grouped_users.items():
            payload = payloads_by_lang.get(lang) or payloads_by_lang.get("uz")
            if not payload:
                continue
            res = await self.execute_broadcast(bot, payload, user_ids)
            total_success += res["success"]
            total_failed += res["failed"]
            total_count += res["total"]
        return {"success": total_success, "failed": total_failed, "total": total_count}

    async def start_background_segmented_broadcast(
        self,
        payloads_by_lang: dict[str, dict[str, Any]],
        grouped_users: dict[str, list[int]],
        admin_id: int,
    ) -> str:
        from tezemoji.infrastructure.container import container

        task_id: str = await container.task_queue().enqueue_segmented_broadcast(
            payloads_by_lang, grouped_users, admin_id
        )
        return task_id

    def build_live_broadcast_progress_text(self, progress: dict[str, Any]) -> str:
        percent = progress.get("percent", 0)
        bar = texts.get_progress_bar(percent)
        status_icon = (
            "🟢"
            if progress.get("status") == "running"
            else ("✅" if progress.get("status") == "done" else "❌")
        )
        return apply_premium_emojis(
            f"{status_icon} <b>Broadcast Pro: Live Progress</b>\n\n📊 Holat: <code>{progress.get('status', 'starting').upper()}</code>\n📈 Progress: <code>{percent}%</code>\n{bar}\n\n✅ Muvaffaqiyatli: <code>{progress.get('success', 0)}</code>\n❌ Xatolik: <code>{progress.get('failed', 0)}</code>\n👥 Jami: <code>{progress.get('total', 0)}</code>"
        )

    async def set_ad_from_message(self, message: Message) -> dict[str, Any]:
        from tezemoji.infrastructure.db.repositories import ad_repository

        payload = self._message_to_ad_payload(message)
        if payload is None:
            return {
                "ok": False,
                "text": apply_premium_emojis("❌ Qo'llab-quvvatlanmaydigan xabar turi."),
            }
        await ad_repository.set_ad_payload(payload)
        return {"ok": True, "interval": await ad_repository.get_ad_interval()}

    async def remove_ad(self) -> None:
        from tezemoji.infrastructure.db.repositories import ad_repository

        await ad_repository.set_ad_payload(None)

    async def set_ad_interval(self, interval: int) -> dict[str, Any]:
        from tezemoji.infrastructure.db.repositories import ad_repository

        if interval < 1:
            return {"ok": False, "text": apply_premium_emojis("❌ Oraliq kamida 1 bo'lishi kerak.")}
        await ad_repository.set_ad_interval(interval)
        return {"ok": True, "interval": interval}

    def _message_to_ad_payload(self, message: Message) -> dict[str, Any] | None:
        def _ents(ents: list[MessageEntity] | None) -> list[dict[str, Any]]:
            return [e.model_dump(exclude_none=True) for e in ents] if ents else []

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

    def build_broadcast_keyboard(
        self, buttons: list[dict[str, Any]]
    ) -> InlineKeyboardMarkup | None:
        if not buttons:
            return None
        return InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text=b["text"], url=b["url"])] for b in buttons]
        )

    def parse_schedbroadcast_args(self, text: str | None) -> dict[str, Any]:
        args = (text or "").split()
        if len(args) < 3:
            return {
                "ok": False,
                "text": "❌ Foydalanish: <code>/schedbroadcast &lt;YYYY-MM-DD&gt; &lt;HH:MM&gt;</code>",
            }
        try:
            scheduled_at = datetime.strptime(f"{args[1]} {args[2]}", "%Y-%m-%d %H:%M")
        except ValueError:
            return {"ok": False, "text": "❌ Noto'g'ri sana/vaqt formati."}
        return {"ok": True, "scheduled_at": scheduled_at}
