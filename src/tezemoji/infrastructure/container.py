from __future__ import annotations

from collections.abc import AsyncGenerator

import asyncpg
from dependency_injector import containers, providers
from redis.asyncio import Redis

from tezemoji.config import settings as config
from tezemoji.infrastructure.db.repositories.pg.ad_repository import PostgresAdRepository
from tezemoji.infrastructure.db.repositories.pg.analytics_repository import (
    PostgresAnalyticsRepository,
)
from tezemoji.infrastructure.db.repositories.pg.cache_repository import PostgresCacheRepository
from tezemoji.modules.admin.application.admin_service import AdminService
from tezemoji.modules.admin.application.commands.ban_user import BanUserHandler, UnbanUserHandler
from tezemoji.modules.admin.application.commands.create_promo import CreatePromoHandler
from tezemoji.modules.admin.application.commands.deactivate_promo import DeactivatePromoHandler
from tezemoji.modules.admin.application.commands.grant_premium import GrantPremiumHandler
from tezemoji.modules.admin.application.commands.revoke_premium import RevokePremiumHandler
from tezemoji.modules.admin.application.queries.get_dashboard import GetAdminDashboardHandler
from tezemoji.modules.admin.application.queries.get_health_snapshot import GetHealthSnapshotHandler
from tezemoji.modules.admin.application.queries.list_promos import ListPromosHandler
from tezemoji.modules.admin.infrastructure.pg.audit_repository import PostgresAuditRepository
from tezemoji.modules.premium.application.commands.activate_premium import ActivatePremiumHandler
from tezemoji.modules.premium.application.commands.redeem_promo import RedeemPromoHandler
from tezemoji.modules.premium.application.premium_service import PremiumService
from tezemoji.modules.premium.application.queries.build_invoice_payload import (
    BuildInvoicePayloadHandler,
)
from tezemoji.modules.premium.application.queries.get_premium_view import GetPremiumViewHandler
from tezemoji.modules.premium.infrastructure.pg.premium_repository import PostgresPremiumRepository
from tezemoji.modules.processing.application.commands.convert_sticker import ConvertStickerHandler
from tezemoji.modules.processing.infrastructure.celery_task_queue import CeleryTaskQueueAdapter
from tezemoji.modules.shared.cqrs import CommandBus, QueryBus
from tezemoji.modules.users.application.commands.register_user import RegisterUserHandler
from tezemoji.modules.users.application.queries.get_format_view import GetFormatViewHandler
from tezemoji.modules.users.application.queries.get_history_view import GetHistoryViewHandler
from tezemoji.modules.users.application.queries.get_invite_view import GetInviteViewHandler
from tezemoji.modules.users.application.queries.get_user_stats import GetUserStatsQueryHandler
from tezemoji.modules.users.application.queries.get_welcome_view import GetWelcomeViewHandler
from tezemoji.modules.users.application.user_service import UserService
from tezemoji.modules.users.infrastructure.pg.user_repository import PostgresUserRepository


async def _init_pool() -> AsyncGenerator[asyncpg.Pool]:
    pool = await asyncpg.create_pool(
        dsn=config.POSTGRES_DSN,
        min_size=2,
        max_size=15,
        command_timeout=10,
    )
    yield pool
    await pool.close()


async def _init_redis() -> AsyncGenerator[Redis]:
    client = Redis(
        host=config.REDIS_HOST,
        port=config.REDIS_PORT,
        db=config.REDIS_DB,
        password=config.REDIS_PASSWORD,
        decode_responses=True,
        socket_timeout=1.0,
        socket_connect_timeout=1.0,
    )
    yield client
    await client.aclose()


_WIRE_PACKAGES = [
    "tezemoji.presentation.bot.handlers",
    "tezemoji.presentation.bot.middleware",
    "tezemoji.modules",
]


class Container(containers.DeclarativeContainer):
    """Top-level application container.

    Wiring is done explicitly via ``container.wire()`` at startup (see bot_app.py)
    to avoid circular imports caused by auto-wiring during Container instantiation.
    """

    # ── Infrastructure resources ────────────────────────────────────────────
    db_pool: providers.Resource[asyncpg.Pool] = providers.Resource(_init_pool)
    redis: providers.Resource[Redis] = providers.Resource(_init_redis)

    # ── Repository singletons ───────────────────────────────────────────────
    user_repo: providers.Singleton[PostgresUserRepository] = providers.Singleton(
        PostgresUserRepository
    )
    premium_repo: providers.Singleton[PostgresPremiumRepository] = providers.Singleton(
        PostgresPremiumRepository
    )
    cache_repo: providers.Singleton[PostgresCacheRepository] = providers.Singleton(
        PostgresCacheRepository
    )
    analytics_repo: providers.Singleton[PostgresAnalyticsRepository] = providers.Singleton(
        PostgresAnalyticsRepository
    )
    ad_repo: providers.Singleton[PostgresAdRepository] = providers.Singleton(PostgresAdRepository)
    audit_repo: providers.Singleton[PostgresAuditRepository] = providers.Singleton(
        PostgresAuditRepository
    )
    task_queue: providers.Singleton[CeleryTaskQueueAdapter] = providers.Singleton(
        CeleryTaskQueueAdapter
    )

    # ── CQRS buses ─────────────────────────────────────────────────────────
    command_bus: providers.Singleton[CommandBus] = providers.Singleton(CommandBus)
    query_bus: providers.Singleton[QueryBus] = providers.Singleton(QueryBus)

    # ── Users command handlers ──────────────────────────────────────────────
    register_user_handler: providers.Singleton[RegisterUserHandler] = providers.Singleton(
        RegisterUserHandler,
        user_repo=user_repo,
        event_bus=providers.Object(None),
    )

    # ── Users query handlers ────────────────────────────────────────────────
    get_user_stats_handler: providers.Singleton[GetUserStatsQueryHandler] = providers.Singleton(
        GetUserStatsQueryHandler,
        user_repo=user_repo,
        premium_repo=premium_repo,
    )
    get_welcome_view_handler: providers.Singleton[GetWelcomeViewHandler] = providers.Singleton(
        GetWelcomeViewHandler,
        user_repo=user_repo,
    )
    get_invite_view_handler: providers.Singleton[GetInviteViewHandler] = providers.Singleton(
        GetInviteViewHandler,
        user_repo=user_repo,
    )
    get_history_view_handler: providers.Singleton[GetHistoryViewHandler] = providers.Singleton(
        GetHistoryViewHandler,
        user_repo=user_repo,
    )
    get_format_view_handler: providers.Singleton[GetFormatViewHandler] = providers.Singleton(
        GetFormatViewHandler,
        user_repo=user_repo,
    )

    # ── Premium command handlers ────────────────────────────────────────────
    activate_premium_handler: providers.Singleton[ActivatePremiumHandler] = providers.Singleton(
        ActivatePremiumHandler,
        premium_repo=premium_repo,
        user_repo=user_repo,
        audit_repo=audit_repo,
    )
    redeem_promo_handler: providers.Singleton[RedeemPromoHandler] = providers.Singleton(
        RedeemPromoHandler,
        premium_repo=premium_repo,
        user_repo=user_repo,
        audit_repo=audit_repo,
    )

    # ── Premium query handlers ──────────────────────────────────────────────
    get_premium_view_handler: providers.Singleton[GetPremiumViewHandler] = providers.Singleton(
        GetPremiumViewHandler,
        user_repo=user_repo,
        premium_repo=premium_repo,
    )
    build_invoice_payload_handler: providers.Singleton[BuildInvoicePayloadHandler] = (
        providers.Singleton(
            BuildInvoicePayloadHandler,
            user_repo=user_repo,
        )
    )

    # ── Services ─────────────────────────────────────────────────────────────
    premium_service: providers.Singleton[PremiumService] = providers.Singleton(
        PremiumService,
        premium_repo=premium_repo,
        user_repo=user_repo,
        audit_repo=audit_repo,
    )

    user_service: providers.Singleton[UserService] = providers.Singleton(
        UserService,
        user_repo=user_repo,
        premium_repo=premium_repo,
    )

    admin_service: providers.Singleton[AdminService] = providers.Singleton(
        AdminService,
        analytics_repo=analytics_repo,
        audit_repo=audit_repo,
        premium_repo=premium_repo,
        user_repo=user_repo,
    )

    # ── Admin command handlers ──────────────────────────────────────────────
    ban_user_handler: providers.Singleton[BanUserHandler] = providers.Singleton(BanUserHandler)
    unban_user_handler: providers.Singleton[UnbanUserHandler] = providers.Singleton(
        UnbanUserHandler
    )
    grant_premium_handler: providers.Singleton[GrantPremiumHandler] = providers.Singleton(
        GrantPremiumHandler
    )
    revoke_premium_handler: providers.Singleton[RevokePremiumHandler] = providers.Singleton(
        RevokePremiumHandler
    )
    create_promo_handler: providers.Singleton[CreatePromoHandler] = providers.Singleton(
        CreatePromoHandler
    )
    deactivate_promo_handler: providers.Singleton[DeactivatePromoHandler] = providers.Singleton(
        DeactivatePromoHandler
    )

    # ── Admin query handlers ────────────────────────────────────────────────
    get_admin_dashboard_handler: providers.Singleton[GetAdminDashboardHandler] = (
        providers.Singleton(GetAdminDashboardHandler)
    )
    get_health_snapshot_handler: providers.Singleton[GetHealthSnapshotHandler] = (
        providers.Singleton(GetHealthSnapshotHandler)
    )
    list_promos_handler: providers.Singleton[ListPromosHandler] = providers.Singleton(
        ListPromosHandler
    )

    # ── Processing command handlers ─────────────────────────────────────────
    convert_sticker_handler: providers.Singleton[ConvertStickerHandler] = providers.Singleton(
        ConvertStickerHandler
    )


def _wire_buses(c: Container) -> None:
    """Register all handlers with CommandBus and QueryBus."""
    from tezemoji.modules.admin.application.commands.ban_user import (
        BanUserCommand,
        UnbanUserCommand,
    )
    from tezemoji.modules.admin.application.commands.create_promo import CreatePromoCommand
    from tezemoji.modules.admin.application.commands.deactivate_promo import DeactivatePromoCommand
    from tezemoji.modules.admin.application.commands.grant_premium import GrantPremiumCommand
    from tezemoji.modules.admin.application.commands.revoke_premium import RevokePremiumCommand
    from tezemoji.modules.admin.application.queries.get_dashboard import GetAdminDashboardQuery
    from tezemoji.modules.admin.application.queries.get_health_snapshot import (
        GetHealthSnapshotQuery,
    )
    from tezemoji.modules.admin.application.queries.list_promos import ListPromosQuery
    from tezemoji.modules.premium.application.commands.activate_premium import (
        ActivatePremiumCommand,
    )
    from tezemoji.modules.premium.application.commands.redeem_promo import RedeemPromoCommand
    from tezemoji.modules.premium.application.queries.build_invoice_payload import (
        BuildInvoicePayloadQuery,
    )
    from tezemoji.modules.premium.application.queries.get_premium_view import GetPremiumViewQuery
    from tezemoji.modules.processing.application.commands.convert_sticker import (
        ConvertStickerCommand,
    )
    from tezemoji.modules.users.application.commands.register_user import RegisterUserCommand
    from tezemoji.modules.users.application.queries.get_format_view import GetFormatViewQuery
    from tezemoji.modules.users.application.queries.get_history_view import GetHistoryViewQuery
    from tezemoji.modules.users.application.queries.get_invite_view import GetInviteViewQuery
    from tezemoji.modules.users.application.queries.get_user_stats import GetUserStatsQuery
    from tezemoji.modules.users.application.queries.get_welcome_view import GetWelcomeViewQuery

    cb = c.command_bus()
    cb.register(RegisterUserCommand, c.register_user_handler())
    cb.register(BanUserCommand, c.ban_user_handler())
    cb.register(UnbanUserCommand, c.unban_user_handler())
    cb.register(ActivatePremiumCommand, c.activate_premium_handler())
    cb.register(RedeemPromoCommand, c.redeem_promo_handler())
    cb.register(GrantPremiumCommand, c.grant_premium_handler())
    cb.register(RevokePremiumCommand, c.revoke_premium_handler())
    cb.register(CreatePromoCommand, c.create_promo_handler())
    cb.register(DeactivatePromoCommand, c.deactivate_promo_handler())
    cb.register(ConvertStickerCommand, c.convert_sticker_handler())

    qb = c.query_bus()
    qb.register(GetUserStatsQuery, c.get_user_stats_handler())
    qb.register(GetWelcomeViewQuery, c.get_welcome_view_handler())
    qb.register(GetInviteViewQuery, c.get_invite_view_handler())
    qb.register(GetHistoryViewQuery, c.get_history_view_handler())
    qb.register(GetFormatViewQuery, c.get_format_view_handler())
    qb.register(GetPremiumViewQuery, c.get_premium_view_handler())
    qb.register(BuildInvoicePayloadQuery, c.build_invoice_payload_handler())
    qb.register(GetAdminDashboardQuery, c.get_admin_dashboard_handler())
    qb.register(GetHealthSnapshotQuery, c.get_health_snapshot_handler())
    qb.register(ListPromosQuery, c.list_promos_handler())


# Module-level singleton — import and use everywhere
container = Container()
