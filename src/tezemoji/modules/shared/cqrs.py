from __future__ import annotations

"""CQRS base classes.

Commands mutate state and return nothing.
Queries read state and return a typed result.
Handlers encapsulate the logic for a single command or query.
"""

from dataclasses import dataclass
from typing import Generic, TypeVar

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
    """Base for command handlers. handle() returns None (fire-and-forget)."""

    async def handle(self, command: _C) -> None:
        raise NotImplementedError


class QueryHandler(Generic[_Q, _R]):
    """Base for query handlers. handle() returns a value of type _R."""

    async def handle(self, query: _Q) -> _R:
        raise NotImplementedError
