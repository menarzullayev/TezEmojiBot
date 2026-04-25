from __future__ import annotations
from typing import Optional, Union
"""Celery beat scheduler — standalone entrypoint.

Usage:
    python -m tezemoji.runtime.beat_entrypoint
    # or as Celery app reference:
    celery -A tezemoji.runtime.beat_entrypoint beat --loglevel=info

Always run exactly one beat instance — duplicate beats cause duplicate task dispatches.
"""


from tezemoji.infrastructure.observability.logger import setup_logger
from tezemoji.infrastructure.queue.celery_app import app

if __name__ == "__main__":
    setup_logger()
    app.start(["beat", "--loglevel=info"])
