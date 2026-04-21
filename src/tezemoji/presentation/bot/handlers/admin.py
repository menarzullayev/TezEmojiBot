import time

from aiogram import Bot, Router, types
from aiogram.filters import Command
from loguru import logger

from tezemoji.infrastructure.db.repositories import cache_repository, user_repository
from tezemoji.modules.admin.application import admin_service

router = Router()


# ─── /admin — Statistika ────────────────────────────────────────────────────
@router.message(Command("admin"))
async def cmd_admin(message: types.Message):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return

    stats = await admin_service.get_admin_dashboard()
    response = admin_service.build_admin_dashboard_text(stats)

    logger.info("Admin panel: user_id={}", message.from_user.id)  # from_user checked above
    await message.answer(response, parse_mode="HTML")


# ─── /broadcast — Hammaga xabar ─────────────────────────────────────────────
@router.message(Command("broadcast"))
async def cmd_broadcast(message: types.Message, bot: Bot):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return

    broadcast_msg = admin_service.parse_broadcast_text(message.text)
    if not broadcast_msg:
        await message.answer(
            admin_service.build_admin_error("Xabar matnini kiriting: <code>/broadcast Salom!</code>"),
            parse_mode="HTML",
        )
        return

    user_ids = await user_repository.get_all_user_ids()
    count = 0
    failed = 0

    status_msg = await message.answer(admin_service.build_broadcast_prompt(len(user_ids)), parse_mode="HTML")

    for uid in user_ids:
        try:
            await bot.send_message(uid, broadcast_msg)
            count += 1
        except Exception:
            failed += 1

    await status_msg.edit_text(
        admin_service.build_broadcast_result(count, failed, len(user_ids)),
        parse_mode="HTML",
    )
    logger.info("Broadcast: admin={}, muvaffaqiyatli={}, xatolik={}", message.from_user.id, count, failed)  # from_user checked above


# ─── /errors — Oxirgi xatolar ───────────────────────────────────────────────
@router.message(Command("errors"))
async def cmd_errors(message: types.Message):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return

    errors = admin_service.get_recent_error_payload(10)
    await message.answer(admin_service.build_errors_text(errors), parse_mode="HTML")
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

    snapshot = await admin_service.get_runtime_health_snapshot()
    await msg.edit_text(admin_service.build_ping_text(snapshot, latency), parse_mode="HTML")
    logger.info("/ping: latency={}ms, mem={}MB, uptime={}", latency, snapshot["memory_mb"], snapshot["uptime"])

# ─── /clearcache — Keshni tozalash ───────────────────────────────────────────
@router.message(Command("clearcache"))
async def cmd_clear_cache(message: types.Message):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return

    await cache_repository.clear_cache()
    await message.answer("🧹 Barcha kesh (Redis + SQLite) muvaffaqiyatli tozalandi!", parse_mode="HTML")


# ─── /givepremium — Premium berish ───────────────────────────────────────────
@router.message(Command("givepremium"))
async def cmd_give_premium(message: types.Message):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return
    result = await admin_service.grant_premium_from_command(message.text)
    await message.answer(result["text"], parse_mode="HTML")
    if result["ok"]:
        logger.info(
            "Admin givepremium: admin={}, user={}, months={}, days={}",
            message.from_user.id,
            result["user_id"],
            result["months"],
            result["days"],
        )


# ─── /genpromo — Promo kod yaratish ──────────────────────────────────────────
@router.message(Command("genpromo"))
async def cmd_gen_promo(message: types.Message):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return
    result = await admin_service.create_promo_from_command(message.text, message.from_user.id)
    await message.answer(result["text"], parse_mode="HTML")
    if result["ok"]:
        logger.info(
            "Admin genpromo: admin={}, code={}, months={}, max_uses={}",
            message.from_user.id,
            result["code"],
            result["months"],
            result["max_uses"],
        )


# ─── /listpromos — Promo kodlar ro'yxati ─────────────────────────────────────
@router.message(Command("listpromos"))
async def cmd_list_promos(message: types.Message):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return
    await message.answer(await admin_service.list_promos_view(), parse_mode="HTML")


# ─── /delpromo — Promo kodni o'chirish ───────────────────────────────────────
@router.message(Command("delpromo"))
async def cmd_del_promo(message: types.Message):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return
    result = await admin_service.deactivate_promo_from_command(message.text)
    await message.answer(result["text"], parse_mode="HTML")
    if "code" in result:
        logger.info("Admin delpromo: admin={}, code={}, ok={}", message.from_user.id, result["code"], result["ok"])


# ─── /revokepremium — Premiumni bekor qilish ─────────────────────────────────
@router.message(Command("revokepremium"))
async def cmd_revoke_premium(message: types.Message):
    if not message.from_user or not admin_service.is_admin(message.from_user.id):
        return
    result = await admin_service.revoke_premium_from_command(message.text)
    await message.answer(result["text"], parse_mode="HTML")
    if result["ok"]:
        logger.info("Admin revokepremium: admin={}, user={}", message.from_user.id, result["user_id"])
