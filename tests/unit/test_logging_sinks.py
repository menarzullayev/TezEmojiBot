"""What ``setup_logger`` sends where. Input goes through stdlib ``logging``, which both the old and the
new implementation must capture, so the same file runs before and after the logging library change."""

from __future__ import annotations

import importlib
import io
import json
import logging
import sys

import pytest

module = importlib.import_module("tezemoji.infrastructure.observability.logger")


@pytest.fixture
def sinks(tmp_path, monkeypatch):
    root_handlers, root_level = list(logging.getLogger().handlers), logging.getLogger().level
    monkeypatch.setattr(module, "__file__", str(tmp_path / "observability" / "logger.py"))
    console = io.StringIO()  # the console sink binds to whatever sys.stderr is at set-up time
    monkeypatch.setattr(sys, "stderr", console)
    module.setup_logger()
    module._error_store.clear()

    def read() -> tuple[str, str, list[str]]:
        for handler in logging.getLogger().handlers:
            handler.flush()
        _complete()
        logs = tmp_path / "logs"
        text = "".join(p.read_text(encoding="utf-8") for p in sorted(logs.glob("bot_[0-9]*.log")))
        lines = [
            line
            for p in sorted(logs.glob("bot_json_*.log"))
            for line in p.read_text(encoding="utf-8").splitlines()
        ]
        return console.getvalue(), text, lines

    yield read
    _shutdown()
    logging.getLogger().handlers[:] = root_handlers
    logging.getLogger().setLevel(root_level)
    module._error_store.clear()


def _loguru():
    """The old implementation's logger object, or None."""
    library = getattr(module, "logger", None)
    return library if type(library).__module__.startswith("loguru") else None


def _complete() -> None:
    if (library := _loguru()) is not None:
        library.complete()


def _shutdown() -> None:
    if (library := _loguru()) is not None:
        library.remove()
    for handler in list(logging.getLogger().handlers):
        handler.close()


def test_levels_per_sink(sinks):
    log = logging.getLogger("some.library")
    log.debug("dbg-marker %s", 1)
    log.info("info-marker %s", 2)
    log.error("error-marker %s", 3)
    console, text, lines = sinks()
    assert (
        "dbg-marker" not in console and "info-marker 2" in console and "error-marker 3" in console
    )
    assert "dbg-marker 1" in text and "info-marker 2" in text and "error-marker 3" in text
    joined = "\n".join(lines)
    assert "dbg-marker" not in joined and "info-marker 2" in joined and "error-marker 3" in joined
    assert all(isinstance(json.loads(line), dict) for line in lines)


def test_text_line_carries_level(sinks):
    logging.getLogger("x").warning("where-marker")
    _console, text, _lines = sinks()
    line = next(line for line in text.splitlines() if "where-marker" in line)
    assert "warning" in line.lower()


def test_exception_traceback_reaches_every_sink(sinks):
    try:
        raise KeyError("kaboom-marker")
    except KeyError:
        logging.getLogger("x").exception("handler failed")
    console, text, lines = sinks()
    for output in (console, text, "\n".join(lines)):
        assert "handler failed" in output and "KeyError" in output and "kaboom-marker" in output
        assert "Traceback" in output


def test_error_store_keeps_errors_only_with_source(sinks):
    def failing_job():
        logging.getLogger("x").error("store-marker %s", 7)

    logging.getLogger("x").warning("not stored")
    failing_job()
    sinks()
    (entry,) = [
        e
        for e in module.get_recent_errors(50)
        if "marker" in e["message"] or "stored" in e["message"]
    ]
    assert set(entry) == {"time", "level", "message", "module", "function", "line"}
    assert "store-marker 7" in entry["message"]
    # the old handler reported logging internals as the source; the correct source is checked separately
    assert entry["level"] == "ERROR" and entry["module"] and entry["function"]
    assert isinstance(entry["line"], int) and len(entry["time"]) == 19


def test_error_store_is_bounded(sinks):
    for i in range(60):
        logging.getLogger("x").error("bounded %s", i)
    sinks()
    entries = module.get_recent_errors(100)
    assert len(entries) == 50 and "bounded 59" in entries[0]["message"]


def test_aiogram_debug_is_dropped(sinks):
    logging.getLogger("aiogram.dispatcher").debug("aiogram-debug-marker")
    logging.getLogger("aiogram.dispatcher").info("aiogram-info-marker")
    _console, text, _lines = sinks()
    assert "aiogram-debug-marker" not in text and "aiogram-info-marker" in text


def test_setup_twice_does_not_duplicate(sinks):
    module.setup_logger()
    logging.getLogger("x").info("once-marker")
    _console, text, _lines = sinks()
    assert text.count("once-marker") == 1
