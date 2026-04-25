from typing import Optional, Union
"""Premium module — infrastructure slice.

Re-exports the adapters and interfaces this module depends on.
"""

from tezemoji.infrastructure.db.repositories.adapters import PremiumRepositoryAdapter
from tezemoji.infrastructure.interfaces import IPremiumRepository

__all__ = [
    "IPremiumRepository",
    "PremiumRepositoryAdapter",
]
