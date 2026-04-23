from __future__ import annotations

from contextlib import asynccontextmanager

import asyncpg

from tezemoji.config import settings as config

_pool: asyncpg.Pool | None = None


def get_pool() -> asyncpg.Pool | None:
    return _pool


@asynccontextmanager
async def db_session():
    pool = get_pool()
    assert pool is not None, "Database not initialized"
    async with pool.acquire() as conn:
        yield conn


async def init_db() -> None:
    global _pool
    if _pool is not None:
        return

    _pool = await asyncpg.create_pool(
        dsn=config.POSTGRES_DSN,
        min_size=2,
        max_size=15,
        command_timeout=10,
    )


async def close_db() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
