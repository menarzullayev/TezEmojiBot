import asyncio

from aiogram import BaseMiddleware, Bot, Dispatcher, types
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllPrivateChats,
    BotCommandScopeChatMember,
)
from loguru import logger

from tezemoji.config import settings as config
from tezemoji.infrastructure.db.database import init_db
from tezemoji.infrastructure.observability.logger import setup_logger
from tezemoji.infrastructure.observability.metrics import bot_updates_total
from tezemoji.modules.processing.infrastructure.processor import clean_temp_on_startup
from tezemoji.presentation.bot.handlers import admin, premium, user
from tezemoji.presentation.bot.middleware import BanCheckMiddleware, ThrottlingMiddleware

from .internal_api import run_internal_server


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
            logger.debug("Update: type={}, id={}", upd_type, event.update_id)
        return await handler(event, data)


def create_dispatcher() -> Dispatcher:
    dp = Dispatcher()
    dp.update.outer_middleware(UpdateLoggingMiddleware())
    dp.message.middleware(BanCheckMiddleware())
    dp.callback_query.middleware(BanCheckMiddleware())
    dp.message.middleware(ThrottlingMiddleware(rate_limit=1.0))
    dp.include_router(admin.router)
    dp.include_router(premium.router)
    dp.include_router(user.router)

    @dp.error()
    async def global_error_handler(event: types.ErrorEvent):
        logger.exception("Unhandled error: {}", event.exception)
        return True

    return dp


async def register_bot_commands(bot: Bot) -> None:
    user_commands = {
        None: [
            BotCommand(command="start", description="Start the bot"),
            BotCommand(command="help", description="Guide"),
            BotCommand(command="premium", description="Premium subscription"),
            BotCommand(command="promo", description="Activate promo code"),
            BotCommand(command="stats", description="My statistics"),
            BotCommand(command="mystats", description="My statistics"),
            BotCommand(command="invite", description="Invite friends"),
            BotCommand(command="history", description="Recent downloads"),
            BotCommand(command="format", description="Set default format"),
            BotCommand(command="lang", description="Change language"),
        ],
        "uz": [
            BotCommand(command="start", description="Botni boshlash"),
            BotCommand(command="help", description="Yo'riqnoma"),
            BotCommand(command="premium", description="Premium obuna"),
            BotCommand(command="promo", description="Promo kodni faollashtirish"),
            BotCommand(command="stats", description="Statistikam"),
            BotCommand(command="mystats", description="Statistikam"),
            BotCommand(command="invite", description="Do'stlarni taklif qilish"),
            BotCommand(command="history", description="Oxirgi yuklashlar"),
            BotCommand(command="format", description="Default formatni o'rnatish"),
            BotCommand(command="lang", description="Tilni o'zgartirish"),
        ],
        "ru": [
            BotCommand(command="start", description="Запустить бота"),
            BotCommand(command="help", description="Инструкция"),
            BotCommand(command="premium", description="Подписка Premium"),
            BotCommand(command="promo", description="Активировать промо код"),
            BotCommand(command="stats", description="Моя статистика"),
            BotCommand(command="mystats", description="Моя статистика"),
            BotCommand(command="invite", description="Пригласить друзей"),
            BotCommand(command="history", description="Последние загрузки"),
            BotCommand(command="format", description="Формат по умолчанию"),
            BotCommand(command="lang", description="Изменить язык"),
        ],
        "en": [
            BotCommand(command="start", description="Start the bot"),
            BotCommand(command="help", description="Guide"),
            BotCommand(command="premium", description="Premium subscription"),
            BotCommand(command="promo", description="Activate promo code"),
            BotCommand(command="stats", description="My statistics"),
            BotCommand(command="mystats", description="My statistics"),
            BotCommand(command="invite", description="Invite friends"),
            BotCommand(command="history", description="Recent downloads"),
            BotCommand(command="format", description="Set default format"),
            BotCommand(command="lang", description="Change language"),
        ],
    }

    for lang_code, commands in user_commands.items():
        await bot.set_my_commands(
            commands,
            scope=BotCommandScopeAllPrivateChats(),
            language_code=lang_code,
        )

    admin_commands = [
        BotCommand(command="admin", description="Admin panel"),
        BotCommand(command="broadcast", description="Hammaga xabar (Pro)"),
        BotCommand(command="schedbroadcast", description="Rejalashtirilgan broadcast"),
        BotCommand(command="ban", description="Foydalanuvchini bloklash"),
        BotCommand(command="unban", description="Blokdan chiqarish"),
        BotCommand(command="user", description="Foydalanuvchi profili"),
        BotCommand(command="server", description="Server holati"),
        BotCommand(command="givepremium", description="Premium berish"),
        BotCommand(command="revokepremium", description="Premiumni olish"),
        BotCommand(command="genpromo", description="Promo kod yaratish"),
        BotCommand(command="listpromos", description="Promo kodlar ro'yxati"),
        BotCommand(command="delpromo", description="Promo kodni o'chirish"),
        BotCommand(command="ping", description="Bot sog'ligi"),
        BotCommand(command="errors", description="Oxirgi xatolar"),
        BotCommand(command="clearcache", description="Keshni tozalash"),
    ]
    for admin_id in config.ADMIN_IDS:
        try:
            await bot.set_my_commands(
                admin_commands,
                scope=BotCommandScopeChatMember(chat_id=admin_id, user_id=admin_id),
            )
        except Exception:
            logger.debug("Admin command scope skipped for {}", admin_id)


async def main() -> None:
    setup_logger()

    cleaned = clean_temp_on_startup()
    if cleaned:
        logger.info("Startup cleanup removed {} stale temp entries", cleaned)

    await init_db()

    bot = Bot(token=config.BOT_TOKEN)
    dp = create_dispatcher()
    await register_bot_commands(bot)
    await bot.delete_webhook(drop_pending_updates=True)

    runner = await run_internal_server()
    logger.info("Bot {} polling rejimida ishga tushdi", config.BOT_USERNAME)

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        logger.info("Bot to'xtatilmoqda")
        await runner.cleanup()
        await bot.session.close()


def run() -> None:
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot qo'lda to'xtatildi (Ctrl+C)")
