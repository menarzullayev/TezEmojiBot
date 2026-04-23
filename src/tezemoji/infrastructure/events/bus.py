from __future__ import annotations

"""In-process async Event Bus.

Handlers subscribe to domain event types.
Publisher calls publish() — bus dispatches to all registered handlers.
Errors in one handler do NOT block others (fire-and-forget per handler).

Usage:
    bus = get_event_bus()
    bus.subscribe(StickerConverted, on_sticker_converted)
    await bus.publish(StickerConverted(user_id=1, ...))
"""

import asyncio
from collections import defaultdict
from collections.abc import Awaitable, Callable
from typing import Any

from loguru import logger

from tezemoji.domain.events import DomainEvent

Handler = Callable[[Any], Awaitable[Any]]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type, list[Handler]] = defaultdict(list)

    def subscribe(self, event_type: type[DomainEvent], handler: Handler) -> None:
        self._handlers[event_type].append(handler)
        logger.debug("EventBus: subscribed {} → {}", event_type.__name__, handler.__name__)

    async def publish(self, event: DomainEvent) -> None:
        handlers = self._handlers.get(type(event), [])
        if not handlers:
            return
        await asyncio.gather(
            *[_safe_handle(h, event) for h in handlers],
            return_exceptions=True,
        )

    async def publish_many(self, events: list[DomainEvent]) -> None:
        for event in events:
            await self.publish(event)


async def _safe_handle(handler: Handler, event: DomainEvent) -> None:
    try:
        await handler(event)
    except Exception:
        logger.exception(
            "EventBus handler {} failed for event {}",
            handler.__name__,
            type(event).__name__,
        )


# Module-level singleton
_bus: EventBus | None = None


def get_event_bus() -> EventBus:
    global _bus
    if _bus is None:
        _bus = EventBus()
    return _bus


def reset_event_bus() -> None:
    """Reset singleton — use in tests."""
    global _bus
    _bus = None
