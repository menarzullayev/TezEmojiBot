from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tezemoji.runtime.tasks import (
    execute_segmented_broadcast_task,
)


@pytest.mark.asyncio
async def test_execute_segmented_broadcast_task():
    with patch("tezemoji.runtime.tasks.run_async_task") as mock_run:
        # Signature check says: (payloads_by_lang, grouped_users, admin_id)
        # Bypassing Celery decorator injection by calling .run directly with 3 args
        execute_segmented_broadcast_task.run({}, {}, 1)
        mock_run.assert_called()
