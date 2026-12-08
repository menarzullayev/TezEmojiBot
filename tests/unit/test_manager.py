from __future__ import annotations

"""Tests for utils/manager.py — task lifecycle."""
import asyncio
from unittest.mock import MagicMock


def _make_task(done=False, cancelled=False):
    task = MagicMock(spec=asyncio.Task)
    task.done.return_value = done
    task.cancel = MagicMock()
    return task


def _clear_active_tasks():
    import tezemoji.modules.shared.manager as mgr

    mgr._active_tasks.clear()


# ─── register_task ───────────────────────────────────────────────────────────


def test_register_task_stores_task():
    _clear_active_tasks()
    import tezemoji.modules.shared.manager as mgr

    task = _make_task()
    mgr.register_task(1, task)
    assert mgr._active_tasks[1] is task


def test_register_task_cancels_existing():
    _clear_active_tasks()
    import tezemoji.modules.shared.manager as mgr

    old_task = _make_task(done=False)
    mgr._active_tasks[1] = old_task
    new_task = _make_task()
    mgr.register_task(1, new_task)
    old_task.cancel.assert_called_once()
    assert mgr._active_tasks[1] is new_task


def test_register_task_no_cancel_if_done():
    _clear_active_tasks()
    import tezemoji.modules.shared.manager as mgr

    done_task = _make_task(done=True)
    mgr._active_tasks[1] = done_task
    new_task = _make_task()
    mgr.register_task(1, new_task)
    done_task.cancel.assert_not_called()


def test_register_task_no_existing():
    _clear_active_tasks()
    import tezemoji.modules.shared.manager as mgr

    task = _make_task()
    mgr.register_task(42, task)  # no prior task — must not raise
    assert 42 in mgr._active_tasks


# ─── cancel_task ─────────────────────────────────────────────────────────────


def test_cancel_task_running_returns_true():
    _clear_active_tasks()
    import tezemoji.modules.shared.manager as mgr

    task = _make_task(done=False)
    mgr._active_tasks[1] = task
    result = mgr.cancel_task(1)
    assert result is True
    task.cancel.assert_called_once()


def test_cancel_task_removes_from_active():
    _clear_active_tasks()
    import tezemoji.modules.shared.manager as mgr

    mgr._active_tasks[1] = _make_task(done=False)
    mgr.cancel_task(1)
    assert 1 not in mgr._active_tasks


def test_cancel_task_done_task_returns_false():
    _clear_active_tasks()
    import tezemoji.modules.shared.manager as mgr

    task = _make_task(done=True)
    mgr._active_tasks[1] = task
    result = mgr.cancel_task(1)
    assert result is False
    task.cancel.assert_not_called()


def test_cancel_task_no_task_returns_false():
    _clear_active_tasks()
    import tezemoji.modules.shared.manager as mgr

    result = mgr.cancel_task(999)
    assert result is False


# ─── unregister_task ─────────────────────────────────────────────────────────


def test_unregister_task_removes_without_cancel():
    _clear_active_tasks()
    import tezemoji.modules.shared.manager as mgr

    task = _make_task(done=False)
    mgr._active_tasks[1] = task
    mgr.unregister_task(1)
    assert 1 not in mgr._active_tasks
    task.cancel.assert_not_called()


def test_unregister_task_nonexistent_no_error():
    _clear_active_tasks()
    import tezemoji.modules.shared.manager as mgr

    mgr.unregister_task(999)  # must not raise


def test_unregister_task_leaves_others():
    _clear_active_tasks()
    import tezemoji.modules.shared.manager as mgr

    t1 = _make_task()
    t2 = _make_task()
    mgr._active_tasks[1] = t1
    mgr._active_tasks[2] = t2
    mgr.unregister_task(1)
    assert 2 in mgr._active_tasks
    assert 1 not in mgr._active_tasks
