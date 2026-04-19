import asyncio
from aiogram import Bot, Dispatcher, types, BaseMiddleware
import config
from handlers import user, admin
from db.database import init_db
from utils.logger import setup_logger
from utils.processor import clean_temp_on_startup
from loguru import logger


# ─── Middleware: Barcha update'larni logga yozish ───────────────────────────
class UpdateLoggingMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if isinstance(event, types.Update):
            upd_type = "unknown"
            if event.message: upd_type = f"message ({event.message.content_type})"
            elif event.callback_query: upd_type = f"callback ({event.callback_query.data})"
            elif event.inline_query: upd_type = "inline"
            
            logger.debug("📥 Update received: type={}, id={}", upd_type, event.update_id)
        return await handler(event, data)


async def main():
    # 1. Logger tizimini ishga tushirish
    setup_logger()

    # 2. Startup: eski temp fayllarni tozalash
    cleaned = clean_temp_on_startup()
    if cleaned:
        logger.info("🧹 Startup tozalash: {} ta eski fayl/papka o'chirildi", cleaned)

    # 3. Ma'lumotlar bazasini yaratish
    init_db()
    logger.info("🗄 Ma'lumotlar bazasi tayyor")

    # 4. Bot va dispatcher
    bot = Bot(token=config.BOT_TOKEN)
    dp = Dispatcher()

    # Middleware ro'yxatga olish
    dp.update.outer_middleware(UpdateLoggingMiddleware())

    # 5. Router'larni ro'yxatga olish (Admin birinchi)
    dp.include_router(admin.router)
    dp.include_router(user.router)

    # 6. Global xatolar boshqaruvchisi
    @dp.error()
    async def global_error_handler(event: types.ErrorEvent):
        logger.exception("‼️ Unhandled error: {}", event.exception)
        return True

    logger.info("🚀 Bot {} ishga tushdi!", config.BOT_USERNAME)

    # 7. Polling boshlash
    try:
        await dp.start_polling(bot)
    finally:
        logger.info("🛑 Bot to'xtatilmoqda...")
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("⛔ Bot qo'lda to'xtatildi (Ctrl+C)")
