from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Generic, TypeVar

_C = TypeVar("_C")
_Q = TypeVar("_Q")
_R = TypeVar("_R")


@dataclass(frozen=True)
class Command:
    """Marker base for all write operations."""


@dataclass(frozen=True)
class Query(Generic[_R]):
    """Marker base for all read operations. _R is the return type."""


class CommandHandler(Generic[_C]):
    """Base for command handlers. handle() may return a result or None."""

    async def handle(self, command: _C) -> Any:
        raise NotImplementedError


class QueryHandler(Generic[_Q, _R]):
    """Base for query handlers. handle() returns a value of type _R."""

    async def handle(self, query: _Q) -> _R:
        raise NotImplementedError


class CommandBus:
    """Routes commands to their registered handlers."""

    def __init__(self) -> None:
        self._handlers: dict[type, CommandHandler[Any]] = {}

    def register(self, command_type: type, handler: CommandHandler[Any]) -> None:
        self._handlers[command_type] = handler

    async def dispatch(self, command: Command) -> Any:
        handler = self._handlers.get(type(command))
        if handler is None:
            raise LookupError(f"No handler registered for {type(command).__name__}")
        return await handler.handle(command)


class QueryBus:
    """Routes queries to their registered handlers."""

    def __init__(self) -> None:
        self._handlers: dict[type, QueryHandler[Any, Any]] = {}

    def register(self, query_type: type, handler: QueryHandler[Any, Any]) -> None:
        self._handlers[query_type] = handler

    async def dispatch(self, query: Query[_R]) -> _R:
        handler = self._handlers.get(type(query))
        if handler is None:
            raise LookupError(f"No handler registered for {type(query).__name__}")
        result: _R = await handler.handle(query)
        return result
