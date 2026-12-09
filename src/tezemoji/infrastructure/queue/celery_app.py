from __future__ import annotations

import logging
from typing import Any

from celery import Celery
from celery.signals import beat_init, worker_process_init, worker_ready

from tezemoji.config import settings as config
from tezemoji.infrastructure.observability.tracing import init_tracing

app = Celery(
    "tez_emoji_bot",
    broker=config.CELERY_BROKER_URL,
    backend=config.CELERY_RESULT_BACKEND,
    include=["tezemoji.runtime.tasks"],
)

app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    worker_concurrency=config.CONCURRENT_RENDERS,
    task_soft_time_limit=120,  # 2 min: raises SoftTimeLimitExceeded for graceful cleanup
    task_time_limit=150,  # 2.5 min: SIGKILL if soft limit ignored
    worker_prefetch_multiplier=1,  # each worker picks up 1 task at a time
    task_acks_late=True,  # ack after completion, re-queue on crash
    task_reject_on_worker_lost=True,
    beat_schedule={
        "dispatch-scheduled-broadcasts": {
            "task": "tezemoji.runtime.tasks.dispatch_scheduled_broadcasts_task",
            "schedule": 60.0,  # every 60 seconds
        },
    },
)


def init_worker_tracing(**kwargs: Any) -> None:
    """Initialize tracing inside prefork worker processes."""
    try:
        init_tracing(service_name=config.OTEL_WORKER_SERVICE_NAME)
        logging.getLogger(__name__).info(
            "Worker tracing initialized for %s",
            config.OTEL_WORKER_SERVICE_NAME,
        )
    except Exception as exc:
        logging.getLogger(__name__).warning("Worker tracing init failed: %s", exc)


worker_process_init.connect(init_worker_tracing)


def init_beat_tracing(**kwargs: Any) -> None:
    """Initialize tracing for the Celery beat process."""
    try:
        init_tracing(service_name=config.OTEL_WORKER_SERVICE_NAME)
        logging.getLogger(__name__).info(
            "Beat tracing initialized for %s",
            config.OTEL_WORKER_SERVICE_NAME,
        )
    except Exception as exc:
        logging.getLogger(__name__).warning("Beat tracing init failed: %s", exc)


beat_init.connect(init_beat_tracing)


def start_worker_metrics_server(**kwargs: Any) -> None:
    """Expose Prometheus metrics for the Celery worker on the configured host/port."""
    try:
        from prometheus_client import start_http_server

        from tezemoji.infrastructure.observability.metrics import registry

        start_http_server(
            port=config.WORKER_METRICS_PORT,
            addr=config.WORKER_METRICS_HOST,
            registry=registry,
        )
        logging.getLogger(__name__).info(
            "Worker metrics server listening on http://%s:%s",
            config.WORKER_METRICS_HOST,
            config.WORKER_METRICS_PORT,
        )
    except Exception as exc:
        logging.getLogger(__name__).warning("Worker metrics server failed to start: %s", exc)


worker_ready.connect(start_worker_metrics_server)
