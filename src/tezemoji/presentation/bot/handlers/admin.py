from __future__ import annotations

import asyncio
import json
import re
import time
from typing import Any

import structlog
from aiogram import Bot, F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import MessageEntity
from dependency_injector.wiring import Provide, inject

from tezemoji.config import settings as config
from tezemoji.infrastructure.container import Container, container
from tezemoji.infrastructure.db.repositories import (
    broadcast_repository,
    cache_repository,
)
from tezemoji.infrastructure.interfaces import IAuditRepository
from tezemoji.modules.shared.texts import apply_premium_emojis
from tezemoji.modules.users.infrastructure import user_repository

logger = structlog.get_logger(__name__)

router = Router()


class BroadcastStates(StatesGroup):
    waiting_lang_selection = State()
    waiting_dynamic_content = State()
    waiting_sched_content = State()


AVAILABLE_LANGS = [("🇺🇿 UZ", "uz"), ("🇷🇺 RU", "ru"), ("🇬🇧 EN", "en"), ("🇹🇷 TR", "tr")]


def build_lang_selection_kb(selected_langs: list[str]) -> types.InlineKeyboardMarkup:
    rows = []
    row = []
    for text, code in AVAILABLE_LANGS:
        check = "✅ " if code in selected_langs else ""
        row.append(
            types.InlineKeyboardButton(text=f"{check}{text}", callback_data=f"bclang:{code}")
        )
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)

    rows.append([types.InlineKeyboardButton(text="➡️ Davom etish", callback_data="bclang:next")])
    return types.InlineKeyboardMarkup(inline_keyboard=rows)


class SetAdStates(StatesGroup):
    waiting_content = State()


# ─── helpers ─────────────────────────────────────────────────────────────────

_BUTTON_RE = re.compile(r"\[([^|\[\], ]+)\|([^\]]+)\]")


def _parse_button_lines(text: str) -> tuple[str, list[dict[str, Any]]]:
    buttons = [
        {"text": m.group(1).strip(), "url": m.group(2).strip()} for m in _BUTTON_RE.finditer(text)
    ]
    clean = _BUTTON_RE.sub("", text).strip()
    return clean, buttons


def _serialize_entities(entities: list[MessageEntity] | None) -> list[dict[str, Any]]:
    return [e.model_dump() for e in entities] if entities else []


def _parse_message_as_payload(message: types.Message) -> dict[str, Any] | None:
    if message.text:
        clean, buttons = _parse_button_lines(message.text)
        return {
            "type": "text",
            "text": clean,
            "file_id": None,
            "entities": _serialize_entities(message.entities),
            "buttons": buttons,
        }
    if message.photo:
        caption = message.caption or ""
        clean, buttons = _parse_button_lines(caption)
        return {
            "type": "photo",
            "text": clean,
            "file_id": message.photo[-1].file_id,
            "entities": _serialize_entities(message.caption_entities),
            "buttons": buttons,
        }
    if message.video:
        caption = message.caption or ""
        clean, buttons = _parse_button_lines(caption)
        return {
            "type": "video",
            "text": clean,
            "file_id": message.video.file_id,
            "entities": _serialize_entities(message.caption_entities),
            "buttons": buttons,
        }
    return None


# ─── /admin — Statistika ─────────────────────────────────────────────────────


@router.message(Command("admin"))
async def cmd_admin(message: types.Message) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    stats = await container.admin_service().get_admin_dashboard()
    await message.answer(
        container.admin_service().build_admin_dashboard_text(stats), parse_mode="HTML"
    )
    logger.info("admin_panel_opened", admin_id=message.from_user.id)


# ─── /ban — Foydalanuvchini bloklash ─────────────────────────────────────────


@router.message(Command("ban"))
async def cmd_ban(message: types.Message) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    result = await container.admin_service().ban_user_from_command(
        message.text, message.from_user.id
    )
    await message.answer(result["text"], parse_mode="HTML")
    if result["ok"]:
        logger.info("admin_ban", admin_id=message.from_user.id, user_id=result["user_id"])


# ─── /unban — Blokdan chiqarish ──────────────────────────────────────────────


@router.message(Command("unban"))
async def cmd_unban(message: types.Message) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    result = await container.admin_service().unban_user_from_command(
        message.text, admin_id=message.from_user.id
    )
    await message.answer(result["text"], parse_mode="HTML")
    if result["ok"]:
        logger.info("admin_unban", admin_id=message.from_user.id, user_id=result["user_id"])


# ─── /user — Foydalanuvchi profili ───────────────────────────────────────────


@router.message(Command("user"))
async def cmd_user_profile(message: types.Message) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    result = await container.admin_service().get_user_profile_view(message.text)
    await message.answer(result["text"], parse_mode="HTML")


# ─── /server — Kengaytirilgan server holati ──────────────────────────────────


@router.message(Command("server"))
async def cmd_server(message: types.Message) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    snapshot = await container.admin_service().get_enhanced_health_snapshot()
    await message.answer(
        container.admin_service().build_server_health_text(snapshot), parse_mode="HTML"
    )
    logger.info("admin_server_command", admin_id=message.from_user.id)


# ─── /broadcast — Broadcast Pro (FSM) ────────────────────────────────────────


@router.message(Command("broadcast"))
async def cmd_broadcast(message: types.Message, state: FSMContext, bot: Bot) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return

    # Backward compat: /broadcast text → send immediately
    inline_text = container.admin_service().parse_broadcast_text(message.text)
    if inline_text:
        # Offset adjustment: remove "/broadcast " prefix length from entity offsets
        match = re.match(r"/broadcast\s*", message.text or "")
        prefix_len = len(match.group(0)) if match else 0
        entities = []
        for e in message.entities or []:
            if e.type == "bot_command":
                continue
            new_offset = e.offset - prefix_len
            if new_offset >= 0:
                d = e.model_dump(exclude_none=True)
                d["offset"] = new_offset
                entities.append(d)

        user_ids = await user_repository.get_all_active_user_ids()
        total_users = len(user_ids)
        status_msg = await message.answer(
            container.admin_service().build_broadcast_prompt(total_users), parse_mode="HTML"
        )

        payload = {
            "type": "text",
            "text": inline_text,
            "file_id": None,
            "entities": entities,
            "buttons": [],
        }

        # Dispatch background task via segmented logic (single segment 'uz')
        payloads = {"uz": payload}
        grouped_users = {"uz": user_ids}
        task_id = await container.admin_service().start_background_segmented_broadcast(
            payloads, grouped_users, message.from_user.id
        )

        # Monitoring loop
        progress_key = f"broadcast_progress:{task_id}"
        last_percent = -1

        for _ in range(300):
            await asyncio.sleep(2.5)
            raw_progress = await config.redis_client.get(progress_key)
            if not raw_progress:
                continue

            progress = json.loads(raw_progress)
            current_percent = progress.get("percent", 0)

            if current_percent != last_percent or progress.get("status") != "running":
                await status_msg.edit_text(
                    container.admin_service().build_live_broadcast_progress_text(progress),
                    parse_mode="HTML",
                )
                last_percent = current_percent

            if progress.get("status") in ["done", "failed"]:
                break

        logger.info("broadcast_started", admin_id=message.from_user.id, task_id=task_id)
        return

    # FSM mode: prompt for language selection
    await state.set_state(BroadcastStates.waiting_lang_selection)
    await state.update_data(selected_langs=["uz"])

    await message.answer(
        "📢 <b>Broadcast Pro (Segmentlangan)</b>\n\n"
        "Qaysi til guruhlariga xabar yubormoqchisiz? Tanlang:\n"
        "Bekor qilish: <code>/cancel</code>",
        reply_markup=build_lang_selection_kb(["uz"]),
        parse_mode="HTML",
    )


@router.message(Command("cancel"), BroadcastStates.waiting_lang_selection)
@router.message(Command("cancel"), BroadcastStates.waiting_dynamic_content)
async def cancel_broadcast(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(apply_premium_emojis("❌ Broadcast bekor qilindi."))


@router.callback_query(F.data.startswith("bclang:"), BroadcastStates.waiting_lang_selection)
async def handle_bclang_toggle(callback: types.CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not container.admin_service().is_admin(callback.from_user.id):
        return
    if not callback.data:
        return

    action = callback.data.split(":")[1]
    data = await state.get_data()
    selected_langs = data.get("selected_langs", [])

    if action == "next":
        if not selected_langs:
            await callback.answer("Kamida 1 ta til tanlang!", show_alert=True)
            return

        await state.update_data(current_lang_idx=0, payloads={})
        await state.set_state(BroadcastStates.waiting_dynamic_content)

        first_lang = selected_langs[0]
        if isinstance(callback.message, types.Message):
            await callback.message.edit_text(
                f"📢 <b>Broadcast Pro</b>\n\n"
                f"Hozirgi navbat: <b>{first_lang.upper()}</b> tili uchun.\n"
                f"Matn, rasm yoki video yuboring.\n"
                f"Inline tugmalar: <code>[Matn | https://url.com]</code>\n\n"
                f"Bekor qilish: <code>/cancel</code>",
                parse_mode="HTML",
            )
        return

    if action in selected_langs:
        selected_langs.remove(action)
    else:
        selected_langs.append(action)

    await state.update_data(selected_langs=selected_langs)
    if isinstance(callback.message, types.Message):
        await callback.message.edit_reply_markup(
            reply_markup=build_lang_selection_kb(selected_langs)
        )
    await callback.answer()


@router.message(BroadcastStates.waiting_dynamic_content)
async def handle_broadcast_dynamic_content(
    message: types.Message, state: FSMContext, bot: Bot
) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        await state.clear()
        return

    payload = _parse_message_as_payload(message)
    if not payload:
        await message.answer(apply_premium_emojis("⚠️ Faqat matn, rasm yoki video yuboring."))
        return

    data = await state.get_data()
    selected_langs = data.get("selected_langs", [])
    current_lang_idx = data.get("current_lang_idx", 0)
    payloads = data.get("payloads", {})

    current_lang = selected_langs[current_lang_idx]
    payloads[current_lang] = payload

    current_lang_idx += 1
    if current_lang_idx < len(selected_langs):
        await state.update_data(current_lang_idx=current_lang_idx, payloads=payloads)
        next_lang = selected_langs[current_lang_idx]
        await message.answer(
            f"✅ <b>{current_lang.upper()}</b> uchun xabar qabul qilindi.\n\n"
            f"Navbat: <b>{next_lang.upper()}</b> tili uchun xabar yuboring:\n"
            f"Bekor qilish uchun: <code>/cancel</code>",
            parse_mode="HTML",
        )
    else:
        # All payloads collected: start background broadcast
        await state.clear()
        grouped_users = await user_repository.get_active_users_grouped_by_lang()
        total_users = sum(len(users) for users in grouped_users.values())

        # Dispatch background task
        task_id = await container.admin_service().start_background_segmented_broadcast(
            payloads, grouped_users, message.from_user.id
        )

        # Initial status message
        status_msg = await message.answer(
            container.admin_service().build_live_broadcast_progress_text(
                {"status": "starting", "total": total_users}
            ),
            parse_mode="HTML",
        )

        # Monitoring loop
        progress_key = f"broadcast_progress:{task_id}"
        last_percent = -1

        for _ in range(300):  # Max 10-15 minutes of live monitoring (300 * 2-3s)
            await asyncio.sleep(2.5)
            raw_progress = await config.redis_client.get(progress_key)
            if not raw_progress:
                continue

            progress = json.loads(raw_progress)
            current_percent = progress.get("percent", 0)

            # Update UI only if progress changed or it's done
            if current_percent != last_percent or progress.get("status") != "running":
                await status_msg.edit_text(
                    container.admin_service().build_live_broadcast_progress_text(progress),
                    parse_mode="HTML",
                )
                last_percent = current_percent

            if progress.get("status") in ["done", "failed"]:
                break

        logger.info("segmented_broadcast_started", admin_id=message.from_user.id, task_id=task_id)


# ─── /schedbroadcast — Rejalashtirilgan broadcast ────────────────────────────


@router.message(Command("schedbroadcast"))
async def cmd_sched_broadcast(message: types.Message, state: FSMContext) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return

    parsed = container.admin_service().parse_schedbroadcast_args(message.text)
    if not parsed["ok"]:
        await message.answer(parsed["text"], parse_mode="HTML")
        return

    await state.set_state(BroadcastStates.waiting_sched_content)
    await state.update_data(scheduled_at=parsed["scheduled_at"].isoformat())
    scheduled_str = parsed["scheduled_at"].strftime("%d.%m.%Y %H:%M")
    await message.answer(
        f"📅 Vaqt belgilandi: <b>{scheduled_str}</b>\n\n"
        "Broadcast uchun matn, rasm yoki video yuboring.\n"
        "Bekor qilish: <code>/cancel</code>",
        parse_mode="HTML",
    )


@router.message(Command("cancel"), BroadcastStates.waiting_sched_content)
async def cancel_sched_broadcast(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(apply_premium_emojis("❌ Rejalashtirilgan broadcast bekor qilindi."))


@router.message(BroadcastStates.waiting_sched_content)
async def handle_sched_broadcast_content(message: types.Message, state: FSMContext) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        await state.clear()
        return

    payload = _parse_message_as_payload(message)
    if not payload:
        await message.answer(apply_premium_emojis("⚠️ Faqat matn, rasm yoki video yuboring."))
        return

    data = await state.get_data()
    await state.clear()

    from datetime import datetime

    scheduled_at = datetime.fromisoformat(data["scheduled_at"])
    bc_id = await broadcast_repository.create_scheduled_broadcast(
        created_by=message.from_user.id,
        scheduled_at=scheduled_at,
        payload=payload,
    )
    scheduled_str = scheduled_at.strftime("%d.%m.%Y %H:%M")
    await message.answer(
        f"✅ Broadcast #{bc_id} rejalashtirildi: <b>{scheduled_str}</b>\n"
        f"📝 Tur: <b>{payload['type']}</b>",
        parse_mode="HTML",
    )
    logger.info(
        "scheduled_broadcast_created",
        broadcast_id=bc_id,
        admin_id=message.from_user.id,
        scheduled_at=scheduled_at,
    )


# ─── /errors — Oxirgi xatolar ────────────────────────────────────────────────


@router.message(Command("errors"))
async def cmd_errors(message: types.Message) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    errors = container.admin_service().get_recent_error_payload(10)
    await message.answer(container.admin_service().build_errors_text(errors), parse_mode="HTML")
    logger.info("admin_errors_command", admin_id=message.from_user.id, errors_count=len(errors))


# ─── /ping — Health check ─────────────────────────────────────────────────────


@router.message(Command("ping"))
async def cmd_ping(message: types.Message) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    start = time.time()
    msg = await message.answer(apply_premium_emojis("🏓 Pong!"))
    latency = round((time.time() - start) * 1000)
    snapshot = await container.admin_service().get_runtime_health_snapshot()
    await msg.edit_text(
        container.admin_service().build_ping_text(snapshot, latency), parse_mode="HTML"
    )
    logger.info(
        "ping_command",
        latency_ms=latency,
        memory_mb=snapshot["memory_mb"],
        uptime=snapshot["uptime"],
    )


# ─── /clearcache — Keshni tozalash ───────────────────────────────────────────


@router.message(Command("clearcache"))
async def cmd_clear_cache(message: types.Message) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    await cache_repository.clear_cache()
    await message.answer(
        "🧹 Barcha kesh (Redis + SQLite) muvaffaqiyatli tozalandi!", parse_mode="HTML"
    )


# ─── /givepremium — Premium berish ───────────────────────────────────────────


@router.message(Command("givepremium"))
async def cmd_give_premium(message: types.Message) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    result = await container.admin_service().grant_premium_from_command(
        message.text, admin_id=message.from_user.id
    )
    await message.answer(result["text"], parse_mode="HTML")
    if result["ok"]:
        logger.info(
            "admin_premium_granted",
            admin_id=message.from_user.id,
            user_id=result["user_id"],
            months=result["months"],
            days=result["days"],
        )


# ─── /genpromo — Promo kod yaratish ──────────────────────────────────────────


@router.message(Command("genpromo"))
async def cmd_gen_promo(message: types.Message) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    result = await container.admin_service().create_promo_from_command(
        message.text, message.from_user.id
    )
    await message.answer(result["text"], parse_mode="HTML")
    if result["ok"]:
        logger.info(
            "admin_promo_created",
            admin_id=message.from_user.id,
            code=result["code"],
            months=result["months"],
            max_uses=result["max_uses"],
        )


# ─── /listpromos — Promo kodlar ro'yxati ─────────────────────────────────────


@router.message(Command("listpromos"))
async def cmd_list_promos(message: types.Message) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    await message.answer(await container.admin_service().list_promos_view(), parse_mode="HTML")


# ─── /delpromo — Promo kodni o'chirish ───────────────────────────────────────


@router.message(Command("delpromo"))
async def cmd_del_promo(message: types.Message) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    result = await container.admin_service().deactivate_promo_from_command(
        message.text, admin_id=message.from_user.id
    )
    await message.answer(result["text"], parse_mode="HTML")
    if "code" in result:
        logger.info(
            "admin_promo_deleted",
            admin_id=message.from_user.id,
            code=result["code"],
            ok=result["ok"],
        )


# ─── /revokepremium — Premiumni bekor qilish ─────────────────────────────────


@router.message(Command("revokepremium"))
async def cmd_revoke_premium(message: types.Message) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    result = await container.admin_service().revoke_premium_from_command(
        message.text, admin_id=message.from_user.id
    )
    await message.answer(result["text"], parse_mode="HTML")
    if result["ok"]:
        logger.info(
            "admin_premium_revoked",
            admin_id=message.from_user.id,
            user_id=result["user_id"],
        )


# ─── /setad — Reklama o'rnatish ──────────────────────────────────────────────


@router.message(Command("setad"))
async def cmd_setad(message: types.Message, state: FSMContext) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    args = (message.text or "").strip().split(maxsplit=1)
    if len(args) > 1 and args[1].lower() == "off":
        await container.admin_service().remove_ad()
        await message.answer("✅ Reklama o'chirildi.", parse_mode="HTML")
        logger.info("admin_ad_disabled", admin_id=message.from_user.id)
        return
    from tezemoji.infrastructure.db.repositories import ad_repository

    payload = await ad_repository.get_ad_payload()
    interval = await ad_repository.get_ad_interval()
    if payload:
        status = f"♻️ Joriy reklama faol (har {interval} ta yuklashda).\n\nYangi reklama xabarini yuboring yoki bekor qilish uchun /cancel:"
    else:
        status = (
            "📢 Reklama xabarini yuboring (matn, rasm, video yoki GIF).\n\nBekor qilish: /cancel"
        )
    await message.answer(status, parse_mode="HTML")
    await state.set_state(SetAdStates.waiting_content)


@router.message(SetAdStates.waiting_content, Command("cancel"))
async def cmd_setad_cancel(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(apply_premium_emojis("❌ Bekor qilindi."))


@router.message(SetAdStates.waiting_content)
async def cmd_setad_receive(message: types.Message, state: FSMContext) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        await state.clear()
        return
    result = await container.admin_service().set_ad_from_message(message)
    await state.clear()
    if result["ok"]:
        await message.answer(
            f"✅ Reklama o'rnatildi! Har <b>{result['interval']} ta</b> yuklashdan keyin yuboriladi.",
            parse_mode="HTML",
        )
        logger.info("admin_ad_set", admin_id=message.from_user.id)
    else:
        await message.answer(result["text"], parse_mode="HTML")


# ─── /setadinterval — Reklama oralig'ini o'zgartirish ───────────────────────


@router.message(Command("setadinterval"))
async def cmd_setad_interval(message: types.Message) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    parts = (message.text or "").strip().split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer(
            "❌ Foydalanish: <code>/setadinterval 5</code>\nMisol: har 5 ta yuklashdan keyin.",
            parse_mode="HTML",
        )
        return
    result = await container.admin_service().set_ad_interval(int(parts[1]))
    if result["ok"]:
        await message.answer(
            f"✅ Reklama oralig'i <b>{result['interval']}</b> ta yuklashga o'zgartirildi.",
            parse_mode="HTML",
        )
    else:
        await message.answer(result["text"], parse_mode="HTML")


# ─── /auditlog — Audit log ko'rish ───────────────────────────────────────────


@router.message(Command("auditlog"))
@inject
async def cmd_auditlog(
    message: types.Message,
    audit_repo: IAuditRepository = Provide[Container.audit_repo],
) -> None:
    if not message.from_user or not container.admin_service().is_admin(message.from_user.id):
        return
    rows = await audit_repo.get_recent_actions(limit=20)
    if not rows:
        await message.answer("📋 Audit log bo'sh.", parse_mode="HTML")
        return
    lines = ["<b>📋 Audit Log (oxirgi 20 ta)</b>\n"]
    for row in rows:
        ts = str(row.get("created_at", ""))[:16]
        actor = row.get("actor_id", "?")
        action = row.get("action", "?")
        target = row.get("target_id") or "—"
        lines.append(f"<code>{ts}</code> | {actor} → <b>{action}</b> | {target}")
    await message.answer("\n".join(lines), parse_mode="HTML")
    logger.info("admin_audit_log_command", admin_id=message.from_user.id)
