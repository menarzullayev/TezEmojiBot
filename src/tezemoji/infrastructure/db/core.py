from __future__ import annotations

from contextlib import asynccontextmanager
import sys

import asyncpg

import config

_pool: asyncpg.Pool | None = None


def get_pool() -> asyncpg.Pool | None:
    if _pool is not None:
        return _pool
    facade = sys.modules.get("db.database")
    if facade is not None:
        return getattr(facade, "_pool", None)
    return None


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
