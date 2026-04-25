from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Awaitable, Callable
from typing import Any, Protocol, runtime_checkable

from loguru import logger

from tezemoji.domain.events import DomainEvent

Handler = Callable[[Any], Awaitable[Any]]


@runtime_checkable
class IBroker(Protocol):
    """Event broker interface. Swap InMemoryBroker with RabbitMQ/Kafka adapter."""

    def subscribe(self, event_type: type[DomainEvent], handler: Handler) -> None: ...
    async def publish(self, event: DomainEvent) -> None: ...
    async def publish_many(self, events: list[DomainEvent]) -> None: ...


async def _safe_handle(handler: Handler, event: DomainEvent) -> None:
    try:
        await handler(event)
    except Exception:
        logger.exception(
            "Broker handler {} failed for event {}",
            getattr(handler, "__name__", repr(handler)),
            type(event).__name__,
        )


class InMemoryBroker:
    """In-process async broker — equivalent to the original EventBus."""

    def __init__(self) -> None:
        self._handlers: dict[type, list[Handler]] = defaultdict(list)

    def subscribe(self, event_type: type[DomainEvent], handler: Handler) -> None:
        self._handlers[event_type].append(handler)
        logger.debug("Broker: subscribed {} → {}", event_type.__name__, getattr(handler, "__name__", repr(handler)))

    async def publish(self, event: DomainEvent) -> None:
        handlers = self._handlers.get(type(event), [])
        if not handlers:
            return
        await asyncio.gather(*[_safe_handle(h, event) for h in handlers], return_exceptions=True)

    async def publish_many(self, events: list[DomainEvent]) -> None:
        for event in events:
            await self.publish(event)


class RabbitMQBroker:
    """Future adapter — wire aio-pika here. All callers use IBroker, zero changes needed."""

    def __init__(self, connection_url: str) -> None:
        self._url = connection_url

    def subscribe(self, event_type: type[DomainEvent], handler: Handler) -> None:
        logger.warning("RabbitMQBroker.subscribe() not yet implemented — falling back silently")

    async def publish(self, event: DomainEvent) -> None:
        logger.warning("RabbitMQBroker.publish() not yet implemented — event {} dropped", type(event).__name__)

    async def publish_many(self, events: list[DomainEvent]) -> None:
        for event in events:
            await self.publish(event)
