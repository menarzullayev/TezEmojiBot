from __future__ import annotations

# Re-exporting from domain layer as per Enterprise recommendation #5
from tezemoji.domain.interfaces import (
    IAdRepository,
    IAnalyticsRepository,
    IAuditRepository,
    ICacheRepository,
    IPremiumRepository,
    ITaskQueue,
    IUserRepository,
)

__all__ = [
    "IAdRepository",
    "IAnalyticsRepository",
    "IAuditRepository",
    "ICacheRepository",
    "IPremiumRepository",
    "ITaskQueue",
    "IUserRepository",
]
