"""Processing module — infrastructure slice.

Re-exports task-queue interface and processor utilities.
"""

from tezemoji.infrastructure.interfaces import ITaskQueue
from tezemoji.modules.processing.infrastructure.arq_task_queue import ArqTaskQueueAdapter

from .processor import clean_temp_on_startup

__all__ = [
    "ArqTaskQueueAdapter",
    "ITaskQueue",
    "clean_temp_on_startup",
]
