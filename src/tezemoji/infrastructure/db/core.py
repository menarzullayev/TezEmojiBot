from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import asyncpg

from tezemoji.config import settings as config

_pool: asyncpg.Pool | None = None
_read_pool: asyncpg.Pool | None = None


def get_pool() -> asyncpg.Pool | None:
    return _pool


def get_read_pool() -> asyncpg.Pool | None:
    """Returns read replica pool if configured, falls back to primary."""
    return _read_pool or _pool


@asynccontextmanager
async def db_session() -> AsyncIterator[Any]:
    """Session on primary pool — use in CommandHandlers and UnitOfWork."""
    pool = get_pool()
    assert pool is not None, "Database not initialized"
    async with pool.acquire() as conn:
        yield conn


@asynccontextmanager
async def read_session() -> AsyncIterator[Any]:
    """Session on read replica — use in QueryHandlers for read-only queries."""
    pool = get_read_pool()
    assert pool is not None, "Database not initialized"
    async with pool.acquire() as conn:
        yield conn


async def init_db() -> None:
    global _pool, _read_pool
    if _pool is not None:
        return

    _pool = await asyncpg.create_pool(
        dsn=config.POSTGRES_DSN,
        min_size=2,
        max_size=15,
        command_timeout=10,
    )

    if config.POSTGRES_READ_DSN:
        _read_pool = await asyncpg.create_pool(
            dsn=config.POSTGRES_READ_DSN,
            min_size=2,
            max_size=10,
            command_timeout=10,
        )


async def close_db() -> None:
    global _pool, _read_pool
    if _read_pool is not None:
        await _read_pool.close()
        _read_pool = None
    if _pool is not None:
        await _pool.close()
        _pool = None
