from typing import Optional, Union
"""Admin module — domain slice.

Re-exports the domain objects this module owns or depends on.
Import from here (not from the global domain/) to keep the slice self-contained.
"""

from tezemoji.domain.entities.user import User
from tezemoji.domain.events import UserBanned, UserUnbanned
from tezemoji.domain.exceptions import DomainError, UserBannedError

__all__ = [
    "DomainError",
    "User",
    "UserBanned",
    "UserBannedError",
    "UserUnbanned",
]
