from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware, Bot, Dispatcher, types
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllPrivateChats,
    BotCommandScopeChatMember,
)
from aiohttp import web

from tezemoji.config import settings as config
from tezemoji.domain.events import (
    PremiumActivated,
    ReferralDetected,
    ReferralMilestoneReached,
    StickerConverted,
    UserBanned,
    UserRegistered,
    UserUnbanned,
)
from tezemoji.infrastructure.api import run_gateway
from tezemoji.infrastructure.container import _WIRE_PACKAGES, container
from tezemoji.infrastructure.db.database import init_db
from tezemoji.infrastructure.events import get_event_bus
from tezemoji.infrastructure.events import handlers as event_handlers
from tezemoji.infrastructure.observability.context_aiogram import (
    HandlerLogContext,
    UpdateLogContext,
)
from tezemoji.infrastructure.observability.logger import setup_logger
from tezemoji.infrastructure.observability.metrics import bot_updates_total
from tezemoji.infrastructure.observability.sentry import init_sentry
from tezemoji.infrastructure.observability.tracing import init_tracing
from tezemoji.infrastructure.secrets import start_secret_refresh
from tezemoji.infrastructure.secrets.loader import SecretLoader
from tezemoji.modules.processing.infrastructure.processor import clean_temp_on_startup
from tezemoji.presentation.bot.handlers import admin, premium, user
from tezemoji.presentation.bot.middleware import (
    BanCheckMiddleware,
    ContainerMiddleware,
    ErrorMiddleware,
    ThrottlingMiddleware,
    TracingMiddleware,
)

from .internal_api import run_internal_server

logger = structlog.get_logger(__name__)


class UpdateLoggingMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[types.TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: types.TelegramObject,
        data: dict[str, Any],
    ) -> Any:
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
            logger.debug("update_received", update_type=upd_type, update_id=event.update_id)
        return await handler(event, data)


def create_dispatcher(app_container: Any) -> Dispatcher:
    # FSM state persistence — survives bot restarts
    _redis_fsm_url = (
        f"redis://:{config.REDIS_PASSWORD}@{config.REDIS_HOST}:{config.REDIS_PORT}/{config.REDIS_DB}"
        if config.REDIS_PASSWORD
        else f"redis://{config.REDIS_HOST}:{config.REDIS_PORT}/{config.REDIS_DB}"
    )
    storage = RedisStorage.from_url(
        _redis_fsm_url,
        state_ttl=86400,  # 24h — stale sessions auto-expire
        data_ttl=86400,
    )
    logger.info("fsm_storage_redis")
    dp = Dispatcher(storage=storage)
    dp.update.outer_middleware(UpdateLogContext())
    dp.update.outer_middleware(UpdateLoggingMiddleware())
    dp.message.middleware(HandlerLogContext())
    dp.callback_query.middleware(HandlerLogContext())
    dp.message.outer_middleware(ErrorMiddleware())
    dp.callback_query.outer_middleware(ErrorMiddleware())
    dp.message.outer_middleware(ContainerMiddleware(app_container))
    dp.callback_query.outer_middleware(ContainerMiddleware(app_container))
    dp.message.outer_middleware(TracingMiddleware())
    dp.callback_query.outer_middleware(TracingMiddleware())
    dp.message.middleware(BanCheckMiddleware())
    dp.callback_query.middleware(BanCheckMiddleware())
    dp.message.middleware(ThrottlingMiddleware())
    dp.include_router(admin.router)
    dp.include_router(premium.router)
    dp.include_router(user.router)

    @dp.error()
    async def global_error_handler(event: types.ErrorEvent) -> bool:
        logger.exception("unhandled_error", error=event.exception)
        return True

    return dp


async def register_bot_commands(bot: Bot) -> None:
    user_commands = {
        None: [
            BotCommand(command="start", description="Start the bot"),
            BotCommand(command="help", description="Guide"),
            BotCommand(command="tosticker", description="Image → Sticker (WebP)"),
            BotCommand(command="quality", description="Output quality (Low/Medium/High)"),
            BotCommand(command="format", description="Set default format"),
            BotCommand(command="lang", description="Change language"),
            BotCommand(command="stats", description="My statistics"),
            BotCommand(command="history", description="Recent downloads"),
            BotCommand(command="invite", description="Invite friends"),
            BotCommand(command="premium", description="Premium subscription"),
            BotCommand(command="promo", description="Activate promo code"),
        ],
        "uz": [
            BotCommand(command="start", description="Botni boshlash"),
            BotCommand(command="help", description="Yo'riqnoma"),
            BotCommand(command="tosticker", description="Rasm → Stiker (WebP)"),
            BotCommand(command="quality", description="Chiqish sifati (Low/Medium/High)"),
            BotCommand(command="format", description="Default formatni o'rnatish"),
            BotCommand(command="lang", description="Tilni o'zgartirish"),
            BotCommand(command="stats", description="Statistikam"),
            BotCommand(command="history", description="Oxirgi yuklashlar"),
            BotCommand(command="invite", description="Do'stlarni taklif qilish"),
            BotCommand(command="premium", description="Premium obuna"),
            BotCommand(command="promo", description="Promo kodni faollashtirish"),
        ],
        "ru": [
            BotCommand(command="start", description="Запустить бота"),
            BotCommand(command="help", description="Инструкция"),
            BotCommand(command="tosticker", description="Изображение → Стикер (WebP)"),
            BotCommand(command="quality", description="Качество вывода (Low/Medium/High)"),
            BotCommand(command="format", description="Формат по умолчанию"),
            BotCommand(command="lang", description="Изменить язык"),
            BotCommand(command="stats", description="Моя статистика"),
            BotCommand(command="history", description="Последние загрузки"),
            BotCommand(command="invite", description="Пригласить друзей"),
            BotCommand(command="premium", description="Подписка Premium"),
            BotCommand(command="promo", description="Активировать промо код"),
        ],
        "en": [
            BotCommand(command="start", description="Start the bot"),
            BotCommand(command="help", description="Guide"),
            BotCommand(command="tosticker", description="Image → Sticker (WebP)"),
            BotCommand(command="quality", description="Output quality (Low/Medium/High)"),
            BotCommand(command="format", description="Set default format"),
            BotCommand(command="lang", description="Change language"),
            BotCommand(command="stats", description="My statistics"),
            BotCommand(command="history", description="Recent downloads"),
            BotCommand(command="invite", description="Invite friends"),
            BotCommand(command="premium", description="Premium subscription"),
            BotCommand(command="promo", description="Activate promo code"),
        ],
        "tr": [
            BotCommand(command="start", description="Botu başlat"),
            BotCommand(command="help", description="Kılavuz"),
            BotCommand(command="tosticker", description="Resim → Sticker (WebP)"),
            BotCommand(command="quality", description="Çıkış kalitesi (Low/Medium/High)"),
            BotCommand(command="format", description="Varsayılan format"),
            BotCommand(command="lang", description="Dil değiştir"),
            BotCommand(command="stats", description="İstatistiklerim"),
            BotCommand(command="history", description="Son indirmeler"),
            BotCommand(command="invite", description="Arkadaş davet et"),
            BotCommand(command="premium", description="Premium abonelik"),
            BotCommand(command="promo", description="Promo kodu aktifleştir"),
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
        BotCommand(command="auditlog", description="Audit log (oxirgi amallar)"),
    ]
    for admin_id in config.ADMIN_IDS:
        try:
            await bot.set_my_commands(
                admin_commands,
                scope=BotCommandScopeChatMember(chat_id=admin_id, user_id=admin_id),
            )
        except Exception:
            logger.debug("admin_command_scope_skipped", admin_id=admin_id)


async def main() -> None:
    setup_logger()
    init_sentry()

    # Inject emoji map into shared texts module (decouples texts.py from config)
    from tezemoji.modules.shared.texts import configure_emoji_map

    configure_emoji_map(config.EMOJI_TO_ID)

    # Secret management — Vault (if configured) or .env fallback
    secret_loader = None
    if config.VAULT_URL and (
        config.VAULT_TOKEN or (config.VAULT_ROLE_ID and config.VAULT_SECRET_ID)
    ):
        secret_loader = start_secret_refresh(
            config.VAULT_URL,
            vault_token=config.VAULT_TOKEN,
            role_id=config.VAULT_ROLE_ID,
            secret_id=config.VAULT_SECRET_ID,
        )
        logger.info("vault_enabled", vault_url=config.VAULT_URL)
    else:
        logger.info("vault_not_configured")

    # Init distributed tracing (Jaeger)
    init_tracing(service_name=config.OTEL_BOT_SERVICE_NAME)
    logger.info("tracing_initialized")

    cleaned = clean_temp_on_startup()
    if cleaned:
        logger.info("startup_cleanup_removed", entries_count=cleaned)

    await init_db()

    # Init DI container resources (pool + redis managed by container)
    init_resources = container.init_resources()
    if init_resources is not None:
        await init_resources
    logger.info("di_container_initialized")

    # Wire DI container after all modules are fully loaded (avoids circular imports)
    container.wire(packages=_WIRE_PACKAGES)
    logger.info("di_container_wired")

    # Start Vault background refresh now that the event loop is running
    if secret_loader is not None:
        secret_loader.start_background_refresh()

    # Register event handlers (EDA wiring)
    bus = get_event_bus()
    bus.subscribe(StickerConverted, event_handlers.on_sticker_converted_ad)
    bus.subscribe(StickerConverted, event_handlers.on_sticker_converted_metrics)
    bus.subscribe(UserRegistered, event_handlers.on_user_registered)
    bus.subscribe(ReferralDetected, event_handlers.on_referral_detected)
    bus.subscribe(ReferralMilestoneReached, event_handlers.on_referral_milestone)
    bus.subscribe(PremiumActivated, event_handlers.on_premium_activated)
    bus.subscribe(UserBanned, event_handlers.on_user_banned)
    bus.subscribe(UserUnbanned, event_handlers.on_user_unbanned)
    logger.info("event_bus_handlers_registered")

    # Inject live event_bus into register_user_handler (replaces Object(None) placeholder)
    from dependency_injector import providers as di_providers

    from tezemoji.modules.users.application.commands.register_user import RegisterUserHandler

    container.register_user_handler.override(
        di_providers.Singleton(
            RegisterUserHandler, user_repo=container.user_repo, event_bus=di_providers.Object(bus)
        )
    )

    # Wire CQRS buses — must happen after container.wire() so handlers are fully resolved
    from tezemoji.infrastructure.container import _wire_buses

    _wire_buses(container)
    logger.info("cqrs_buses_wired")

    bot = Bot(token=config.BOT_TOKEN)
    dp = create_dispatcher(container)
    await register_bot_commands(bot)

    runner = await run_internal_server()
    gateway_runner = await run_gateway()

    if config.BOT_MODE == "webhook":
        await _run_webhook(bot, dp, runner, gateway_runner, secret_loader, container)
    else:
        await _run_polling(bot, dp, runner, gateway_runner, secret_loader, container)


async def _run_polling(
    bot: Bot,
    dp: Dispatcher,
    runner: web.AppRunner,
    gateway_runner: web.AppRunner,
    secret_loader: SecretLoader | None,
    app_container: Any,
) -> None:
    await bot.delete_webhook(drop_pending_updates=True)
    logger.info("bot_polling_started", bot_username=config.BOT_USERNAME)
    retry_delay = 1
    max_delay = 60

    while True:
        try:
            await dp.start_polling(
                bot,
                allowed_updates=dp.resolve_used_update_types(),
                polling_timeout=30,
            )
            break  # Normal exit
        except Exception as exc:
            logger.error("polling_failed_retrying", error=str(exc), retry_in_s=retry_delay)
            await asyncio.sleep(retry_delay)
            retry_delay = min(retry_delay * 2, max_delay)

    await _shutdown(bot, runner, gateway_runner, secret_loader, app_container)


async def _run_webhook(
    bot: Bot,
    dp: Dispatcher,
    runner: web.AppRunner,
    gateway_runner: web.AppRunner,
    secret_loader: SecretLoader | None,
    app_container: Any,
) -> None:
    from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
    from aiohttp import web

    webhook_url = f"{config.WEBHOOK_BASE_URL}{config.WEBHOOK_PATH}"
    await bot.set_webhook(
        url=webhook_url,
        secret_token=config.WEBHOOK_SECRET or None,
        drop_pending_updates=True,
    )
    logger.info("webhook_set", webhook_url=webhook_url)

    app = web.Application()
    SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        secret_token=config.WEBHOOK_SECRET or None,
    ).register(app, path=config.WEBHOOK_PATH)
    setup_application(app, dp, bot=bot)

    webhook_runner = web.AppRunner(app)
    await webhook_runner.setup()
    site = web.TCPSite(webhook_runner, "0.0.0.0", config.WEBHOOK_PORT)
    await site.start()
    logger.info("webhook_server_listening", webhook_port=config.WEBHOOK_PORT)

    stop_event = asyncio.Event()
    try:
        await stop_event.wait()
    finally:
        await webhook_runner.cleanup()
        await _shutdown(bot, runner, gateway_runner, secret_loader, app_container)


async def _shutdown(
    bot: Bot,
    runner: web.AppRunner,
    gateway_runner: web.AppRunner,
    secret_loader: SecretLoader | None,
    app_container: Any,
) -> None:
    logger.info("bot_stopping")
    if secret_loader is not None:
        secret_loader.stop()
    shutdown_resources = app_container.shutdown_resources()
    if shutdown_resources is not None:
        await shutdown_resources
    await runner.cleanup()
    await gateway_runner.cleanup()
    await bot.session.close()


def run() -> None:
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("bot_stopped_by_user")
