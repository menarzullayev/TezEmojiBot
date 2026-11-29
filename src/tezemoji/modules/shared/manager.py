from __future__ import annotations

import asyncio
from typing import Any

from loguru import logger

# Store running tasks: {user_id: asyncio.Task}
_active_tasks: dict[int, asyncio.Task[Any]] = {}

def register_task(user_id, task):
    """Registers a task for a user. Cancels existing task if any."""
    cancel_task(user_id)
    _active_tasks[user_id] = task
    logger.debug("Task ro'yxatga olindi: user_id={}", user_id)

def cancel_task(user_id):
    """Cancels the active task for a user."""
    task = _active_tasks.pop(user_id, None)
    if task and not task.done():
        task.cancel()
        logger.info("Task bekor qilindi: user_id={}", user_id)
        return True
    return False

def unregister_task(user_id):
    """Removes task from active list without cancelling (e.g. when finished)."""
    _active_tasks.pop(user_id, None)
