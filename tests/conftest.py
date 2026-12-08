from __future__ import annotations

import asyncio
import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Bot

# Settings are read at import time (config/settings.py). Fake, non-secret defaults let the
# suite run in a clean environment; a real environment value still wins.
os.environ.setdefault("BOT_TOKEN", "123456:TEST")
os.environ.setdefault("POSTGRES_DSN", "postgresql://test:test@127.0.0.1:1/test")


@pytest.fixture
def mock_bot():
    bot = AsyncMock(spec=Bot)
    bot.id = 123456789
    bot.username = "test_bot"
    return bot


@pytest.fixture
def mock_redis():
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=None)
    redis.setex = AsyncMock()
    redis.delete = AsyncMock()
    redis.exists = AsyncMock(return_value=False)
    redis.set = AsyncMock(return_value=True)
    return redis


@pytest.fixture(autouse=True)
def patch_redis(mock_redis):
    with patch("tezemoji.config.settings.redis_client", mock_redis):
        yield mock_redis


@pytest.fixture
def mock_db_conn():
    conn = AsyncMock()
    conn.fetchrow = AsyncMock()
    conn.fetch = AsyncMock()
    conn.execute = AsyncMock()
    return conn


@pytest.fixture(autouse=True)
def patch_db_session(mock_db_conn):
    @asyncio.iscoroutinefunction
    async def mock_session():
        class Context:
            async def __aenter__(self):
                return mock_db_conn

            async def __aexit__(self, exc_type, exc, tb):
                pass

        return Context()

    with (
        patch("tezemoji.infrastructure.db.core.db_session", side_effect=mock_session),
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=MagicMock()),
    ):
        yield mock_db_conn
