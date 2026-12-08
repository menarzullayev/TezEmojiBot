from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Awaitable, Callable
from typing import Any, Protocol, runtime_checkable

import structlog

from tezemoji.domain.events import DomainEvent

logger = structlog.get_logger(__name__)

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
            "broker_handler_failed",
            handler=getattr(handler, "__name__", repr(handler)),
            event_type=type(event).__name__,
        )


class InMemoryBroker:
    """In-process async broker — equivalent to the original EventBus."""

    def __init__(self) -> None:
        self._handlers: dict[type, list[Handler]] = defaultdict(list)

    def subscribe(self, event_type: type[DomainEvent], handler: Handler) -> None:
        self._handlers[event_type].append(handler)
        logger.debug(
            "broker_subscribed",
            event_type=event_type.__name__,
            handler=getattr(handler, "__name__", repr(handler)),
        )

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
        logger.warning("rabbitmq_subscribe_not_implemented")

    async def publish(self, event: DomainEvent) -> None:
        logger.warning(
            "rabbitmq_publish_not_implemented_event_dropped",
            event_type=type(event).__name__,
        )

    async def publish_many(self, events: list[DomainEvent]) -> None:
        for event in events:
            await self.publish(event)
