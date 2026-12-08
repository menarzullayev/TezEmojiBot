from __future__ import annotations

"""Smoke tests — verify all standalone entrypoint modules import without errors."""

import importlib

import pytest


@pytest.mark.parametrize(
    "module_path",
    [
        "tezemoji.runtime.bot_entrypoint",
        "tezemoji.runtime.worker_entrypoint",
        "tezemoji.runtime.beat_entrypoint",
    ],
)
def test_entrypoint_importable(module_path: str) -> None:
    mod = importlib.import_module(module_path)
    assert mod is not None
