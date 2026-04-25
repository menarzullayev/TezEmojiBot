from __future__ import annotations
from typing import Optional, Union

from .broker import Handler, IBroker, InMemoryBroker

# Backward-compat alias — existing imports like `from tezemoji.infrastructure.events import get_event_bus`
# continue to work without any changes.
EventBus = InMemoryBroker

_bus: Optional[InMemoryBroker] = None


def get_event_bus() -> InMemoryBroker:
    global _bus
    if _bus is None:
        _bus = InMemoryBroker()
    return _bus


def reset_event_bus() -> None:
    """Reset singleton — use in tests."""
    global _bus
    _bus = None


__all__ = ["EventBus", "Handler", "IBroker", "get_event_bus", "reset_event_bus"]
