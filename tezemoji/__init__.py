"""Compatibility shim so local scripts can import the src-based package."""

from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
__path__ = [str(_ROOT / "src" / "tezemoji")]

