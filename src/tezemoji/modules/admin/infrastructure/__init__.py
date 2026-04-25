from typing import Optional, Union
"""Admin module — infrastructure slice.

Re-exports the adapters and interfaces this module depends on.
"""

from tezemoji.infrastructure.db.repositories.adapters import (
    AuditRepositoryAdapter,
    UserRepositoryAdapter,
)
from tezemoji.infrastructure.interfaces import IAuditRepository, IUserRepository

__all__ = [
    "AuditRepositoryAdapter",
    "IAuditRepository",
    "IUserRepository",
    "UserRepositoryAdapter",
]
