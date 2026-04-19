import asyncio

from aiogram import BaseMiddleware, Bot, Dispatcher, types
from aiohttp import web
from loguru import logger

import config
from db.database import init_db
from handlers import admin, user
from middleware import ThrottlingMiddleware
from utils.logger import setup_logger
from utils.metrics import bot_updates_total, get_metrics_response, refresh_user_count
from utils.processor import clean_temp_on_startup

INTERNAL_HOST = "127.0.0.1"
INTERNAL_PORT = 8080  # Health + metrics (faqat localhost)


# ─── HTTP Handlers ────────────────────────────────────────────────────────────

async def handle_metrics(_request: web.Request) -> web.Response:
    await refresh_user_count()
    body, _ = get_metrics_response()
    return web.Response(
        body=body,
        content_type="text/plain",
        charset="utf-8",
        headers={"X-Content-Type-Options": "nosniff"},
    )


async def handle_health(_request: web.Request) -> web.Response:
    from db.database import _pool
    db_ok = _pool is not None
    redis_ok = False
    try:
        await config.redis_client.ping()  # type: ignore[misc]
        redis_ok = True
    except Exception:
        pass
    status = 200 if (db_ok and redis_ok) else 503
    return web.json_response(
        {"status": "ok" if status == 200 else "degraded", "db": db_ok, "redis": redis_ok},
        status=status,
    )


# ─── Middleware ───────────────────────────────────────────────────────────────

class UpdateLoggingMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if isinstance(event, types.Update):
            upd_type = "unknown"
            if event.message:
                upd_type = f"message ({event.message.content_type})"
                bot_updates_total.labels(type="message").inc()
            elif event.callback_query:
                upd_type = f"callback ({event.callback_query.data})"
                bot_updates_total.labels(type="callback").inc()
            elif event.inline_query:
                upd_type = "inline"
                bot_updates_total.labels(type="inline").inc()
            logger.debug("📥 Update: type={}, id={}", upd_type, event.update_id)
        return await handler(event, data)


# ─── Internal web server (metrics + health) ──────────────────────────────────

async def run_internal_server() -> web.AppRunner:
    app = web.Application()
    app.router.add_get("/metrics", handle_metrics)
    app.router.add_get("/health", handle_health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, INTERNAL_HOST, INTERNAL_PORT)
    await site.start()
    logger.info("📊 Internal server: http://{}:{}", INTERNAL_HOST, INTERNAL_PORT)
    return runner


# ─── Main ─────────────────────────────────────────────────────────────────────

async def main():
    setup_logger()

    cleaned = clean_temp_on_startup()
    if cleaned:
        logger.info("🧹 Startup tozalash: {} ta eski fayl/papka o'chirildi", cleaned)

    await init_db()

    bot = Bot(token=config.BOT_TOKEN)
    dp = Dispatcher()

    dp.update.outer_middleware(UpdateLoggingMiddleware())
    dp.message.middleware(ThrottlingMiddleware(rate_limit=1.0))

    dp.include_router(admin.router)
    dp.include_router(user.router)

    @dp.error()
    async def global_error_handler(event: types.ErrorEvent):
        logger.exception("‼️ Unhandled error: {}", event.exception)
        return True

    # Mavjud webhook'ni o'chirish (agar avval o'rnatilgan bo'lsa)
    await bot.delete_webhook(drop_pending_updates=True)
    logger.info("🔗 Webhook o'chirildi, polling rejimi yoqildi")

    runner = await run_internal_server()

    logger.info("🚀 Bot {} polling rejimida ishga tushdi!", config.BOT_USERNAME)

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        logger.info("🛑 Bot to'xtatilmoqda...")
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("⛔ Bot qo'lda to'xtatildi (Ctrl+C)")
