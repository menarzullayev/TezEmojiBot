from __future__ import annotations

"""Smoke tests — verify the standalone entrypoint modules import, and the Celery ones are gone."""

import importlib
import importlib.util

import pytest


@pytest.mark.parametrize(
    "module_path",
    [
        "tezemoji.runtime.bot_entrypoint",
        "tezemoji.runtime.arq_worker",
    ],
)
def test_entrypoint_importable(module_path: str) -> None:
    mod = importlib.import_module(module_path)
    assert mod is not None


@pytest.mark.parametrize(
    "module_path",
    [
        "tezemoji.runtime.worker_entrypoint",
        "tezemoji.runtime.beat_entrypoint",
    ],
)
def test_celery_entrypoint_is_removed(module_path: str) -> None:
    """Negative: the Celery worker and beat entrypoints are removed in step c."""
    assert importlib.util.find_spec(module_path) is None
