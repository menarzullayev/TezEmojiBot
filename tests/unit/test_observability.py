from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import MagicMock, patch

import pytest

from tezemoji.infrastructure.observability.tracing import _parse_resource_attributes
from tezemoji.presentation.bot.middleware.tracing_middleware import TracingMiddleware


def test_parse_resource_attributes_skips_invalid_items():
    attrs = _parse_resource_attributes("team=platform, region=eu-west-1, broken, empty=")
    assert attrs == {"team": "platform", "region": "eu-west-1"}


@pytest.mark.asyncio
async def test_tracing_middleware_records_error_status():
    middleware = TracingMiddleware()
    event = SimpleNamespace(from_user=SimpleNamespace(id=123))
    observe = MagicMock()
    error_inc = MagicMock()

    async def failing_handler(_event, _data):
        raise ValueError("boom")

    with (
        patch(
            "tezemoji.presentation.bot.middleware.tracing_middleware.handler_duration_seconds",
        ) as duration_metric,
        patch(
            "tezemoji.presentation.bot.middleware.tracing_middleware.handler_errors_total",
        ) as error_metric,
    ):
        duration_metric.labels.return_value.observe = observe
        error_metric.labels.return_value.inc = error_inc

        with pytest.raises(ValueError):
            await middleware(failing_handler, cast(Any, event), {})

    duration_metric.labels.assert_called_once_with(handler="failing_handler", status="error")
    error_metric.labels.assert_called_once_with(handler="failing_handler", error_type="ValueError")
    observe.assert_called_once()
    error_inc.assert_called_once()


def test_worker_metrics_server_uses_configured_host_and_port():
    from tezemoji.infrastructure.queue.celery_app import start_worker_metrics_server

    with patch("tezemoji.infrastructure.queue.celery_app.config.WORKER_METRICS_HOST", "127.0.0.7"):
        with patch("tezemoji.infrastructure.queue.celery_app.config.WORKER_METRICS_PORT", 9903):
            with patch("prometheus_client.start_http_server") as start_http_server:
                start_worker_metrics_server()

    _, kwargs = start_http_server.call_args
    assert kwargs["addr"] == "127.0.0.7"
    assert kwargs["port"] == 9903


def test_worker_tracing_init_uses_worker_service_name():
    from tezemoji.infrastructure.queue.celery_app import init_worker_tracing

    with (
        patch(
            "tezemoji.infrastructure.queue.celery_app.config.OTEL_WORKER_SERVICE_NAME",
            "tezemojibot-worker",
        ),
        patch("tezemoji.infrastructure.queue.celery_app.init_tracing") as init_tracing,
    ):
        init_worker_tracing()

    init_tracing.assert_called_once_with(service_name="tezemojibot-worker")


def test_beat_tracing_init_uses_worker_service_name():
    from tezemoji.infrastructure.queue.celery_app import init_beat_tracing

    with (
        patch(
            "tezemoji.infrastructure.queue.celery_app.config.OTEL_WORKER_SERVICE_NAME",
            "tezemojibot-worker",
        ),
        patch("tezemoji.infrastructure.queue.celery_app.init_tracing") as init_tracing,
    ):
        init_beat_tracing()

    init_tracing.assert_called_once_with(service_name="tezemojibot-worker")
