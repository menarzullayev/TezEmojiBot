"""A segmented broadcast that crashes mid-run must not re-send to users already reached."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tezemoji.runtime.tasks import _async_segmented_broadcast


class WorkerKilled(BaseException):
    """Stands in for a worker stop. A BaseException, so the loop's `except Exception` skips it."""


class FakeRedis:
    def __init__(self) -> None:
        self.sets: dict[str, set[str]] = {}
        self.values: dict[str, str] = {}

    async def sismember(self, key: str, member: str) -> bool:
        return member in self.sets.get(key, set())

    async def sadd(self, key: str, member: str) -> None:
        self.sets.setdefault(key, set()).add(member)

    async def expire(self, key: str, seconds: int) -> None:
        return None

    async def setex(self, key: str, seconds: int, value: str) -> None:
        self.values[key] = value


def _bot(sent: list[int], kill_at: int | None = None, fail_uid: int | None = None) -> MagicMock:
    bot = MagicMock()
    bot.session.close = AsyncMock()
    calls = {"n": 0}

    async def send_message(uid: int, *_a: Any, **_k: Any) -> None:
        calls["n"] += 1
        if kill_at is not None and calls["n"] == kill_at:
            raise WorkerKilled()
        if uid == fail_uid:
            raise RuntimeError("blocked by user")
        sent.append(uid)

    bot.send_message = AsyncMock(side_effect=send_message)
    return bot


def _admin_service() -> MagicMock:
    service = MagicMock()
    service.pre_process_broadcast_payloads = MagicMock(
        return_value={
            "uz": {"type": "text", "text": "salom", "file_id": None, "entities": None, "kb": None}
        }
    )
    return service


async def _run(redis: Any, bot: MagicMock, task_id: str, users: list[int]) -> None:
    with (
        patch("tezemoji.runtime.tasks.Bot", return_value=bot),
        patch(
            "tezemoji.infrastructure.container.container.admin_service",
            return_value=_admin_service(),
        ),
        patch("asyncio.sleep", AsyncMock()),
    ):
        await _async_segmented_broadcast(redis, {"uz": {}}, {"uz": users}, 999, task_id)


@pytest.mark.asyncio
async def test_crash_mid_run_then_rerun_sends_each_user_once() -> None:
    redis = FakeRedis()
    users = [1, 2, 3, 4, 5]
    first_sent: list[int] = []
    with pytest.raises(WorkerKilled):
        # Killed on the 3rd send attempt (uid 3): uids 1 and 2 were reached.
        await _run(redis, _bot(first_sent, kill_at=3), "job-1", users)
    assert first_sent == [1, 2]

    second_sent: list[int] = []
    await _run(redis, _bot(second_sent), "job-1", users)

    assert second_sent == [3, 4, 5]  # the re-run skips 1 and 2
    assert sorted(first_sent + second_sent) == users  # each user exactly once


@pytest.mark.asyncio
async def test_rerun_reports_full_success_count() -> None:
    """Users skipped on re-run still count as delivered in the final progress."""
    redis = FakeRedis()
    with pytest.raises(WorkerKilled):
        await _run(redis, _bot([], kill_at=2), "job-2", [1, 2, 3])
    await _run(redis, _bot([]), "job-2", [1, 2, 3])
    final = json.loads(redis.values["broadcast_progress:job-2"])
    assert final["status"] == "done"
    assert final["success"] == 3
    assert final["failed"] == 0


@pytest.mark.asyncio
async def test_failed_send_is_not_marked_and_is_retried_on_rerun() -> None:
    """Negative: a permanent send failure is not marked delivered, so a re-run tries again."""
    redis = FakeRedis()
    await _run(redis, _bot([], fail_uid=2), "job-3", [1, 2, 3])
    assert redis.sets["broadcast_sent:job-3"] == {"1", "3"}

    retried: list[int] = []
    await _run(redis, _bot(retried), "job-3", [1, 2, 3])
    assert retried == [2]
