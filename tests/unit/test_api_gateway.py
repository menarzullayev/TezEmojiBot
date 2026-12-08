"""API Gateway unit tests (no live DB/Redis required)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tezemoji.infrastructure.api.gateway import create_gateway_app
from tezemoji.infrastructure.api.middleware import _rate_counters


@pytest.fixture(autouse=True)
def clear_rate_counters():
    _rate_counters.clear()
    yield
    _rate_counters.clear()


@pytest.fixture
async def client(aiohttp_client):
    app = create_gateway_app()
    return await aiohttp_client(app)


# ── Middleware: Request-ID ─────────────────────────────────────────────────────


class TestRequestIDMiddleware:
    async def test_response_has_request_id(self, client):
        with (
            patch("tezemoji.infrastructure.api.v1.routes.get_pool", return_value=None),
            patch("tezemoji.config.settings.API_KEY", ""),
        ):
            resp = await client.get("/api/v1/health")
        assert "X-Request-ID" in resp.headers

    async def test_echoes_provided_request_id(self, client):
        with (
            patch("tezemoji.infrastructure.api.v1.routes.get_pool", return_value=None),
            patch("tezemoji.config.settings.API_KEY", ""),
        ):
            resp = await client.get("/api/v1/health", headers={"X-Request-ID": "my-id-123"})
        assert resp.headers["X-Request-ID"] == "my-id-123"


# ── Middleware: Auth ───────────────────────────────────────────────────────────


class TestAuthMiddleware:
    async def test_public_health_no_key_needed(self, client):
        with (
            patch("tezemoji.infrastructure.api.v1.routes.get_pool", return_value=None),
            patch("tezemoji.config.settings.API_KEY", "secret"),
        ):
            resp = await client.get("/api/v1/health")
        assert resp.status != 401

    async def test_protected_without_key_returns_401(self, client):
        with patch("tezemoji.config.settings.API_KEY", "secret"):
            resp = await client.get("/api/v1/stats")
        assert resp.status == 401

    async def test_protected_with_wrong_key_returns_401(self, client):
        with patch("tezemoji.config.settings.API_KEY", "secret"):
            resp = await client.get("/api/v1/stats", headers={"X-API-Key": "wrong"})
        assert resp.status == 401

    async def test_protected_with_correct_key_passes(self, client):
        mock_pool = MagicMock()
        mock_conn = AsyncMock()
        mock_conn.fetchval.return_value = 0
        mock_pool.acquire.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)

        with (
            patch("tezemoji.infrastructure.api.v1.routes.get_pool", return_value=mock_pool),
            patch("tezemoji.config.settings.API_KEY", "secret"),
            patch("tezemoji.config.settings.redis_client") as mock_redis,
        ):
            mock_redis.info = AsyncMock(return_value={"used_memory_human": "1M"})
            resp = await client.get("/api/v1/stats", headers={"X-API-Key": "secret"})
        assert resp.status == 200

    async def test_no_api_key_configured_allows_all(self, client):
        mock_pool = MagicMock()
        mock_conn = AsyncMock()
        mock_conn.fetchval.return_value = 0
        mock_pool.acquire.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)

        with (
            patch("tezemoji.infrastructure.api.v1.routes.get_pool", return_value=mock_pool),
            patch("tezemoji.config.settings.API_KEY", ""),
            patch("tezemoji.config.settings.redis_client") as mock_redis,
        ):
            mock_redis.info = AsyncMock(return_value={"used_memory_human": "1M"})
            resp = await client.get("/api/v1/stats")
        assert resp.status == 200


# ── Middleware: Rate Limit ─────────────────────────────────────────────────────


class TestRateLimitMiddleware:
    async def test_too_many_requests_returns_429(self, client):
        import time

        from tezemoji.infrastructure.api import middleware as mw

        now = time.monotonic()
        # aiohttp TestClient connects from 127.0.0.1
        _rate_counters["127.0.0.1"] = [now] * mw._RATE_LIMIT

        with (
            patch("tezemoji.infrastructure.api.v1.routes.get_pool", return_value=None),
            patch("tezemoji.config.settings.API_KEY", ""),
        ):
            resp = await client.get("/api/v1/health")
        assert resp.status == 429
        body = await resp.json()
        assert body["error"] == "Rate limit exceeded"


# ── v1 Routes ─────────────────────────────────────────────────────────────────


class TestV1Routes:
    async def test_health_ok(self, client):
        mock_pool = MagicMock()
        with (
            patch("tezemoji.infrastructure.api.v1.routes.get_pool", return_value=mock_pool),
            patch("tezemoji.config.settings.API_KEY", ""),
            patch("tezemoji.config.settings.redis_client") as mock_redis,
        ):
            mock_redis.ping = AsyncMock()
            resp = await client.get("/api/v1/health")
        assert resp.status == 200
        body = await resp.json()
        assert body["api_version"] == "v1"
        assert body["data"]["status"] == "ok"

    async def test_health_reports_db_false_when_pool_none(self, client):
        with (
            patch("tezemoji.infrastructure.api.v1.routes.get_pool", return_value=None),
            patch("tezemoji.config.settings.API_KEY", ""),
        ):
            resp = await client.get("/api/v1/health")
        body = await resp.json()
        # db must be reported as down; redis may be up or down in test env
        assert body["data"]["db"] is False

    async def test_bot_info(self, client):
        with patch("tezemoji.config.settings.API_KEY", ""):
            resp = await client.get("/api/v1/bot")
        assert resp.status == 200
        body = await resp.json()
        assert "bot_username" in body["data"]
        assert body["api_version"] == "v1"

    async def test_user_not_found(self, client):
        with (
            patch("tezemoji.config.settings.API_KEY", ""),
            patch("tezemoji.infrastructure.api.v1.routes.user_repository") as mock_repo,
        ):
            mock_repo.user_exists = AsyncMock(return_value=False)
            resp = await client.get("/api/v1/users/999")
        assert resp.status == 404

    async def test_user_invalid_id(self, client):
        with patch("tezemoji.config.settings.API_KEY", ""):
            resp = await client.get("/api/v1/users/notanumber")
        assert resp.status == 400  # route matches, handler rejects non-int


# ── v2 Routes ─────────────────────────────────────────────────────────────────


class TestV2Routes:
    async def test_health_v2_has_components(self, client):
        mock_pool = MagicMock()
        with (
            patch("tezemoji.infrastructure.api.v2.routes.get_pool", return_value=mock_pool),
            patch("tezemoji.config.settings.API_KEY", ""),
            patch("tezemoji.config.settings.redis_client") as mock_redis,
        ):
            mock_redis.ping = AsyncMock()
            mock_redis.info = AsyncMock(return_value={"used_memory_human": "2M"})
            resp = await client.get("/api/v2/health")
        assert resp.status == 200
        body = await resp.json()
        assert body["api_version"] == "v2"
        data = body["data"]
        assert "components" in data
        assert "uptime_seconds" in data

    async def test_v2_error_has_code(self, client):
        with (
            patch("tezemoji.config.settings.API_KEY", ""),
            patch("tezemoji.infrastructure.api.v2.routes.get_pool", return_value=None),
            patch("tezemoji.config.settings.redis_client") as mock_redis,
        ):
            mock_redis.ping = AsyncMock(side_effect=Exception("down"))
            resp = await client.get("/api/v2/stats")
        assert resp.status == 503
        body = await resp.json()
        assert body["error"]["code"] == "DB_UNAVAILABLE"

    async def test_v1_v2_isolated(self, client):
        """v1 and v2 health both reachable independently."""
        mock_pool = MagicMock()
        with (
            patch("tezemoji.infrastructure.api.v1.routes.get_pool", return_value=mock_pool),
            patch("tezemoji.infrastructure.api.v2.routes.get_pool", return_value=mock_pool),
            patch("tezemoji.config.settings.API_KEY", ""),
            patch("tezemoji.config.settings.redis_client") as mock_redis,
        ):
            mock_redis.ping = AsyncMock()
            mock_redis.info = AsyncMock(return_value={"used_memory_human": "1M"})
            r1 = await client.get("/api/v1/health")
            r2 = await client.get("/api/v2/health")
        assert r1.status == 200
        assert r2.status == 200
        b1 = await r1.json()
        b2 = await r2.json()
        assert b1["api_version"] == "v1"
        assert b2["api_version"] == "v2"


# ── Response Envelope ─────────────────────────────────────────────────────────


class TestResponseEnvelope:
    async def test_all_responses_have_api_version_and_request_id(self, client):
        with (
            patch("tezemoji.infrastructure.api.v1.routes.get_pool", return_value=None),
            patch("tezemoji.config.settings.API_KEY", ""),
            patch("tezemoji.config.settings.redis_client") as mock_redis,
        ):
            mock_redis.ping = AsyncMock(side_effect=Exception("down"))
            resp = await client.get("/api/v1/health")
        body = await resp.json()
        assert "api_version" in body
        assert "request_id" in body
        assert "data" in body
