from __future__ import annotations

"""UnitOfWork — single asyncpg connection wrapped in an explicit transaction.

Usage inside a command handler:
    async with UnitOfWork() as uow:
        ok = await _some_tx_helper(uow.conn, ...)
        await _another_tx_helper(uow.conn, ...)
    # commits on clean exit, rolls back on any exception
"""

from types import TracebackType

import asyncpg
from asyncpg.transaction import Transaction

from .core import get_pool


class UnitOfWork:
    """Wraps one pooled connection in an explicit SERIALIZABLE transaction."""

    def __init__(self) -> None:
        self._conn: asyncpg.Connection | None = None
        self._tx: Transaction | None = None

    @property
    def conn(self) -> asyncpg.Connection:
        assert self._conn is not None, "UnitOfWork not entered"
        return self._conn

    async def __aenter__(self) -> UnitOfWork:
        pool = get_pool()
        assert pool is not None, "Database pool not initialized"
        self._conn = await pool.acquire()
        self._tx = self._conn.transaction()
        if self._tx is not None:
            await self._tx.start()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        pool = get_pool()
        try:
            if self._tx is not None:
                if exc_type:
                    await self._tx.rollback()
                else:
                    await self._tx.commit()
        finally:
            if pool and self._conn:
                await pool.release(self._conn)
            self._conn = None
