from __future__ import annotations

import asyncio
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

# Store running tasks: {user_id: asyncio.Task}
_active_tasks: dict[int, asyncio.Task[Any]] = {}


def register_task(user_id: int, task: asyncio.Task[Any]) -> None:
    """Registers a task for a user. Cancels existing task if any."""
    cancel_task(user_id)
    _active_tasks[user_id] = task
    logger.debug("task_registered", user_id=user_id)


def cancel_task(user_id: int) -> bool:
    """Cancels the active task for a user."""
    task = _active_tasks.pop(user_id, None)
    if task and not task.done():
        task.cancel()
        logger.info("task_cancelled", user_id=user_id)
        return True
    return False


def unregister_task(user_id: int) -> None:
    """Removes task from active list without cancelling (e.g. when finished)."""
    _active_tasks.pop(user_id, None)
