"""Compatibility shim for repo-root ``python -m tezemoji.cli`` usage."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
__path__ = [str(ROOT / "src" / "tezemoji")]
