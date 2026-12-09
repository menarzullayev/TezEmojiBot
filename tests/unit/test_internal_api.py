from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiohttp import web

from tezemoji.runtime.internal_api import (
    create_internal_app,
    handle_health,
    handle_metrics,
    handle_ready,
)


@pytest.mark.asyncio
async def test_handle_metrics():
    request = MagicMock(spec=web.Request)
    with patch("tezemoji.runtime.internal_api.refresh_user_count", AsyncMock()):
        with patch(
            "tezemoji.infrastructure.observability.readiness.check_db", AsyncMock(return_value=True)
        ):
            with patch("tezemoji.config.settings.redis_client.ping", AsyncMock()):
                with patch("tezemoji.runtime.internal_api.update_component_health"):
                    with patch(
                        "tezemoji.runtime.internal_api.get_metrics_response",
                        return_value=(b"metrics", {}),
                    ):
                        resp = await handle_metrics(request)
                        assert resp.status == 200
                        assert resp.body == b"metrics"


@pytest.mark.asyncio
async def test_handle_health_ok():
    request = MagicMock(spec=web.Request)
    with patch(
        "tezemoji.infrastructure.observability.readiness.check_db", AsyncMock(return_value=True)
    ):
        with patch("tezemoji.config.settings.redis_client.ping", AsyncMock()):
            with patch("tezemoji.runtime.internal_api.update_component_health"):
                resp = await handle_health(request)
                assert resp.status == 200


@pytest.mark.asyncio
async def test_handle_health_degraded():
    request = MagicMock(spec=web.Request)
    with (
        patch(
            "tezemoji.infrastructure.observability.readiness.check_db",
            AsyncMock(return_value=False),
        ),
        patch("tezemoji.config.settings.redis_client.ping", AsyncMock(side_effect=Exception())),
        patch("tezemoji.runtime.internal_api.update_component_health"),
    ):
        resp = await handle_health(request)
        assert resp.status == 503


@pytest.mark.asyncio
async def test_handle_ready():
    request = MagicMock(spec=web.Request)
    with (
        patch(
            "tezemoji.infrastructure.observability.readiness.check_db", AsyncMock(return_value=True)
        ),
        patch(
            "tezemoji.infrastructure.observability.readiness.TELEGRAM.healthy", return_value=True
        ),
    ):
        with patch("tezemoji.config.settings.redis_client.ping", AsyncMock()):
            with patch("tezemoji.runtime.internal_api.update_component_health"):
                resp = await handle_ready(request)
                assert resp.status == 200


def test_create_internal_app():
    app = create_internal_app()
    assert isinstance(app, web.Application)
    assert len(app.router.routes()) >= 3
