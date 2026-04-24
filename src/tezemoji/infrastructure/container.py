from __future__ import annotations

"""Application DI Container.

Manages lifecycle of shared resources (DB pool, Redis) and provides
repository/service instances. Swap providers in tests via container.override().

Usage in tests:
    from unittest.mock import AsyncMock
    from tezemoji.infrastructure.container import container

    with container.user_repo.override(AsyncMock(spec=IUserRepository)):
        ...  # handler uses mock
"""

from collections.abc import AsyncGenerator

import asyncpg
from dependency_injector import containers, providers
from redis.asyncio import Redis

from tezemoji.config import settings as config
from tezemoji.infrastructure.db.repositories.adapters import (
    AdRepositoryAdapter,
    AnalyticsRepositoryAdapter,
    AuditRepositoryAdapter,
    CacheRepositoryAdapter,
    PremiumRepositoryAdapter,
    UserRepositoryAdapter,
)
from tezemoji.infrastructure.queue.adapters import CeleryTaskQueueAdapter
from tezemoji.modules.admin.application.commands.ban_user import BanUserHandler, UnbanUserHandler
from tezemoji.modules.users.application.queries.get_user_stats import GetUserStatsQueryHandler


async def _init_pool() -> AsyncGenerator[asyncpg.Pool, None]:
    pool = await asyncpg.create_pool(
        dsn=config.POSTGRES_DSN,
        min_size=2,
        max_size=15,
        command_timeout=10,
    )
    yield pool
    await pool.close()


async def _init_redis() -> AsyncGenerator[Redis, None]:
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
    user_repo: providers.Singleton[UserRepositoryAdapter] = providers.Singleton(UserRepositoryAdapter)
    premium_repo: providers.Singleton[PremiumRepositoryAdapter] = providers.Singleton(PremiumRepositoryAdapter)
    cache_repo: providers.Singleton[CacheRepositoryAdapter] = providers.Singleton(CacheRepositoryAdapter)
    analytics_repo: providers.Singleton[AnalyticsRepositoryAdapter] = providers.Singleton(AnalyticsRepositoryAdapter)
    ad_repo: providers.Singleton[AdRepositoryAdapter] = providers.Singleton(AdRepositoryAdapter)
    audit_repo: providers.Singleton[AuditRepositoryAdapter] = providers.Singleton(AuditRepositoryAdapter)
    task_queue: providers.Singleton[CeleryTaskQueueAdapter] = providers.Singleton(CeleryTaskQueueAdapter)

    # ── CQRS command / query handlers ──────────────────────────────────────────
    ban_user_handler: providers.Singleton[BanUserHandler] = providers.Singleton(BanUserHandler)
    unban_user_handler: providers.Singleton[UnbanUserHandler] = providers.Singleton(UnbanUserHandler)
    get_user_stats_handler: providers.Singleton[GetUserStatsQueryHandler] = providers.Singleton(
        GetUserStatsQueryHandler,
        user_repo=user_repo,
        premium_repo=premium_repo,
    )


# Module-level singleton — import and use everywhere
container = Container()
