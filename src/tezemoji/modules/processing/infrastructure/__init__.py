"""Processing module — infrastructure slice.

Re-exports task-queue interface and processor utilities.
"""

from tezemoji.infrastructure.interfaces import ITaskQueue
from tezemoji.modules.processing.infrastructure.celery_task_queue import CeleryTaskQueueAdapter

from .processor import clean_temp_on_startup

__all__ = [
    "CeleryTaskQueueAdapter",
    "ITaskQueue",
    "clean_temp_on_startup",
]
