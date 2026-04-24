from __future__ import annotations

"""Tests for utils/logger.py — error store, sink, get_recent_errors."""
from unittest.mock import MagicMock


def _make_record(msg="Test error", module="mod", function="fn", line=10, level="ERROR"):
    record = {
        "time": MagicMock(strftime=lambda fmt: "2026-04-20 12:00:00"),
        "level": MagicMock(name=level),
        "message": msg,
        "module": module,
        "function": function,
        "line": line,
    }
    return record


def _make_loguru_message(msg="Test error", **kwargs):
    record = _make_record(msg, **kwargs)
    message = MagicMock()
    message.record = record
    return message


# ─── get_recent_errors ───────────────────────────────────────────────────────

def test_get_recent_errors_empty():
    from tezemoji.infrastructure.observability.logger import _error_store, get_recent_errors
    _error_store.clear()
    assert get_recent_errors() == []


def test_get_recent_errors_returns_newest_first():
    from tezemoji.infrastructure.observability.logger import _error_store, get_recent_errors
    _error_store.clear()
    _error_store.append({"message": "first"})
    _error_store.append({"message": "second"})
    _error_store.append({"message": "third"})
    result = get_recent_errors(3)
    assert result[0]["message"] == "third"
    assert result[1]["message"] == "second"
    assert result[2]["message"] == "first"


def test_get_recent_errors_respects_count():
    from tezemoji.infrastructure.observability.logger import _error_store, get_recent_errors
    _error_store.clear()
    for i in range(20):
        _error_store.append({"message": f"error {i}"})
    result = get_recent_errors(5)
    assert len(result) == 5


def test_get_recent_errors_count_exceeds_store():
    from tezemoji.infrastructure.observability.logger import _error_store, get_recent_errors
    _error_store.clear()
    _error_store.append({"message": "only one"})
    result = get_recent_errors(10)
    assert len(result) == 1


# ─── _error_sink ─────────────────────────────────────────────────────────────

def test_error_sink_appends_to_store():
    from tezemoji.infrastructure.observability.logger import _error_sink, _error_store
    _error_store.clear()
    msg = _make_loguru_message("Something broke")
    _error_sink(msg)
    assert len(_error_store) == 1


def test_error_sink_stores_correct_fields():
    from tezemoji.infrastructure.observability.logger import _error_sink, _error_store
    _error_store.clear()
    msg = _make_loguru_message("DB connection failed", module="database", function="init_db", line=42)
    _error_sink(msg)
    entry = _error_store[-1]
    assert entry["message"] == "DB connection failed"
    assert entry["module"] == "database"
    assert entry["function"] == "init_db"
    assert entry["line"] == 42
    assert "time" in entry
    assert "level" in entry


def test_error_sink_maxlen_50():
    """Store should not grow beyond 50 entries (deque maxlen)."""
    from tezemoji.infrastructure.observability.logger import _error_sink, _error_store
    _error_store.clear()
    for i in range(60):
        _error_sink(_make_loguru_message(f"error {i}"))
    assert len(_error_store) == 50
    # Most recent should be at the end
    assert _error_store[-1]["message"] == "error 59"


def test_error_sink_oldest_dropped_at_capacity():
    from tezemoji.infrastructure.observability.logger import _error_sink, _error_store
    _error_store.clear()
    for i in range(50):
        _error_sink(_make_loguru_message(f"msg {i}"))
    _error_sink(_make_loguru_message("newest"))
    # First entry (msg 0) should be gone
    messages = [e["message"] for e in _error_store]
    assert "msg 0" not in messages
    assert "newest" in messages
