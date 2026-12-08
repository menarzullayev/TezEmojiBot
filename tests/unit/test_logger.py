from __future__ import annotations

"""Tests for the logging module — error store handler, get_recent_errors."""
import importlib
import logging

module = importlib.import_module("tezemoji.infrastructure.observability.logger")


def _record(msg="Test error", module_name="mod", function="fn", line=10):
    record = logging.LogRecord(
        "t", logging.ERROR, f"/x/{module_name}.py", line, msg, None, None, func=function
    )
    return record


# ─── get_recent_errors ───────────────────────────────────────────────────────


def test_get_recent_errors_empty():
    _error_store, get_recent_errors = module._error_store, module.get_recent_errors
    _error_store.clear()
    assert get_recent_errors() == []


def test_get_recent_errors_returns_newest_first():
    _error_store, get_recent_errors = module._error_store, module.get_recent_errors
    _error_store.clear()
    _error_store.append({"message": "first"})
    _error_store.append({"message": "second"})
    _error_store.append({"message": "third"})
    result = get_recent_errors(3)
    assert result[0]["message"] == "third"
    assert result[1]["message"] == "second"
    assert result[2]["message"] == "first"


def test_get_recent_errors_respects_count():
    _error_store, get_recent_errors = module._error_store, module.get_recent_errors
    _error_store.clear()
    for i in range(20):
        _error_store.append({"message": f"error {i}"})
    result = get_recent_errors(5)
    assert len(result) == 5


def test_get_recent_errors_count_exceeds_store():
    _error_store, get_recent_errors = module._error_store, module.get_recent_errors
    _error_store.clear()
    _error_store.append({"message": "only one"})
    result = get_recent_errors(10)
    assert len(result) == 1


# ─── _error_sink ─────────────────────────────────────────────────────────────


def test_error_sink_appends_to_store():
    _error_store = module._error_store
    _error_sink = module._ErrorStoreHandler().emit
    _error_store.clear()
    msg = _record("Something broke")
    _error_sink(msg)
    assert len(_error_store) == 1


def test_error_sink_stores_correct_fields():
    _error_store = module._error_store
    _error_sink = module._ErrorStoreHandler().emit
    _error_store.clear()
    msg = _record("DB connection failed", module_name="database", function="init_db", line=42)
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
    _error_store = module._error_store
    _error_sink = module._ErrorStoreHandler().emit
    _error_store.clear()
    for i in range(60):
        _error_sink(_record(f"error {i}"))
    assert len(_error_store) == 50
    # Most recent should be at the end
    assert _error_store[-1]["message"] == "error 59"


def test_error_sink_oldest_dropped_at_capacity():
    _error_store = module._error_store
    _error_sink = module._ErrorStoreHandler().emit
    _error_store.clear()
    for i in range(50):
        _error_sink(_record(f"msg {i}"))
    _error_sink(_record("newest"))
    # First entry (msg 0) should be gone
    messages = [e["message"] for e in _error_store]
    assert "msg 0" not in messages
    assert "newest" in messages


def test_error_store_renders_event_fields_and_real_source():
    import structlog

    module._error_store.clear()
    handler = module._ErrorStoreHandler(level=logging.ERROR)
    root = logging.getLogger()
    old_handlers, old_level = list(root.handlers), root.level
    root.handlers[:] = [handler]
    root.setLevel(logging.NOTSET)
    try:
        module.configure_structlog()

        def failing_job():
            structlog.get_logger("some.module").error("job_failed", user_id=7)

        failing_job()
        logging.getLogger("lib").error("stdlib failure %s", 3)
    finally:
        root.handlers[:] = old_handlers
        root.setLevel(old_level)
    second, first = module.get_recent_errors(2)
    assert first["message"] == "job_failed user_id=7"
    assert (first["module"], first["function"]) == ("test_logger", "failing_job")
    assert second["message"] == "stdlib failure 3"
    assert second["module"] == "test_logger"


def test_traceback_never_shows_local_values(tmp_path, monkeypatch, capfd):
    import structlog

    root = logging.getLogger()
    old_handlers, old_level = list(root.handlers), root.level
    monkeypatch.setattr(module, "__file__", str(tmp_path / "observability" / "logger.py"))
    try:
        module.setup_logger()
        try:
            api_token = "s3cr3t-" + "value-123"
            raise RuntimeError(f"boom {len(api_token)}")
        except RuntimeError:
            structlog.get_logger("x").exception("crashed")
        for handler in root.handlers:
            handler.flush()
        written = capfd.readouterr().err + "".join(
            p.read_text(encoding="utf-8") for p in (tmp_path / "logs").glob("*.log")
        )
    finally:
        for handler in list(root.handlers):
            handler.close()
        root.handlers[:] = old_handlers
        root.setLevel(old_level)
    assert "crashed" in written and "RuntimeError: boom" in written
    assert "s3cr3t-value-123" not in written
