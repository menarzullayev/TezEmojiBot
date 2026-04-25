from typing import Optional, Union
"""Premium module — domain slice.

Re-exports the domain objects this module owns or depends on.
"""

from tezemoji.domain.entities.subscription import Subscription
from tezemoji.domain.events import PremiumActivated, PremiumRevoked, PromoRedeemed
from tezemoji.domain.exceptions import (
    InvalidPromoCodeError,
    InvalidSubscriptionPlanError,
)
from tezemoji.domain.value_objects import PromoCode, SubscriptionPlan

__all__ = [
    "InvalidPromoCodeError",
    "InvalidSubscriptionPlanError",
    "PremiumActivated",
    "PremiumRevoked",
    "PromoCode",
    "PromoRedeemed",
    "Subscription",
    "SubscriptionPlan",
]
