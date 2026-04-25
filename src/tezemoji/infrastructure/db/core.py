from __future__ import annotations
from typing import Optional, Union

from contextlib import asynccontextmanager

import asyncpg

from tezemoji.config import settings as config

_pool: Optional[asyncpg.Pool] = None
_read_pool: Optional[asyncpg.Pool] = None


def get_pool() -> Optional[asyncpg.Pool]:
    return _pool


def get_read_pool() -> Optional[asyncpg.Pool]:
    """Returns read replica pool if configured, falls back to primary."""
    return _read_pool or _pool


@asynccontextmanager
async def db_session():
    """Session on primary pool — use in CommandHandlers and UnitOfWork."""
    pool = get_pool()
    assert pool is not None, "Database not initialized"
    async with pool.acquire() as conn:
        yield conn


@asynccontextmanager
async def read_session():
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
