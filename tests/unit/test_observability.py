from __future__ import annotations

import importlib.util
from unittest.mock import patch


def test_worker_metrics_server_uses_configured_host_and_port() -> None:
    from tezemoji.runtime.arq_worker import start_worker_metrics_server

    with patch("tezemoji.runtime.arq_worker.config.WORKER_METRICS_HOST", "127.0.0.7"):
        with patch("tezemoji.runtime.arq_worker.config.WORKER_METRICS_PORT", 9903):
            with patch("prometheus_client.start_http_server") as start_http_server:
                start_worker_metrics_server()

    _, kwargs = start_http_server.call_args
    assert kwargs["addr"] == "127.0.0.7"
    assert kwargs["port"] == 9903


def test_tracing_module_is_removed() -> None:
    assert importlib.util.find_spec("tezemoji.infrastructure.observability.tracing") is None


def test_tracing_middleware_is_removed() -> None:
    module = "tezemoji.presentation.bot.middleware.tracing_middleware"
    assert importlib.util.find_spec(module) is None


def test_arq_worker_has_no_worker_tracing_init() -> None:
    from tezemoji.runtime import arq_worker

    assert not hasattr(arq_worker, "init_worker_tracing")


def test_arq_worker_has_no_beat_tracing_init() -> None:
    from tezemoji.runtime import arq_worker

    assert not hasattr(arq_worker, "init_beat_tracing")
