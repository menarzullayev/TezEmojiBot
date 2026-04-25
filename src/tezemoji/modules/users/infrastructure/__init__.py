from typing import Optional, Union
"""Users module — infrastructure slice.

Re-exports the adapters and interfaces this module depends on.
"""

from tezemoji.infrastructure.db.repositories.adapters import (
    PremiumRepositoryAdapter,
    UserRepositoryAdapter,
)
from tezemoji.infrastructure.interfaces import IPremiumRepository, IUserRepository

__all__ = [
    "IPremiumRepository",
    "IUserRepository",
    "PremiumRepositoryAdapter",
    "UserRepositoryAdapter",
]
