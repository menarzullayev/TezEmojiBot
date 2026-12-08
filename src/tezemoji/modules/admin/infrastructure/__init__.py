"""Admin module: infrastructure slice.

Audit repository lives in submodules. The shared adapters and interfaces are exposed lazily
(PEP 562): importing them eagerly here creates a cycle through
tezemoji.infrastructure.db.repositories.adapters, which imports this package.
"""

from __future__ import annotations

from typing import Any

__all__ = [
    "AuditRepositoryAdapter",
    "IAuditRepository",
    "IUserRepository",
    "UserRepositoryAdapter",
]


def __getattr__(name: str) -> Any:
    if name in {"AuditRepositoryAdapter", "UserRepositoryAdapter"}:
        from tezemoji.infrastructure.db.repositories import adapters

        return getattr(adapters, name)
    if name in {"IAuditRepository", "IUserRepository"}:
        from tezemoji.infrastructure import interfaces

        return getattr(interfaces, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
