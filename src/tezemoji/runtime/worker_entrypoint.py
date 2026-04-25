from __future__ import annotations
from typing import Optional, Union
"""Celery worker process — standalone entrypoint.

Usage:
    python -m tezemoji.runtime.worker_entrypoint
    # or as Celery app reference:
    celery -A tezemoji.runtime.worker_entrypoint worker --loglevel=info
"""


from tezemoji.infrastructure.observability.logger import setup_logger
from tezemoji.infrastructure.observability.sentry import init_sentry
from tezemoji.infrastructure.queue.celery_app import app

if __name__ == "__main__":
    setup_logger()
    init_sentry()
    app.worker_main(["worker", "--loglevel=info"])
