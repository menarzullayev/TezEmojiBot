from __future__ import annotations
from typing import Optional, Union

"""Domain exceptions — business rule violations, not infrastructure errors."""


class DomainError(Exception):
    """Base for all domain errors."""
    i18n_key: str = "error_generic"


class InvalidLanguageError(DomainError):
    i18n_key = "error_generic"
    def __init__(self, code: str) -> None:
        super().__init__(f"Unsupported language: {code!r}")


class InvalidFormatError(DomainError):
    i18n_key = "error_unsupported"
    def __init__(self, fmt: str) -> None:
        super().__init__(f"Unsupported format: {fmt!r}")


class InvalidPromoCodeError(DomainError):
    i18n_key = "promo_not_found"
    def __init__(self, code: str) -> None:
        super().__init__(f"Promo code format invalid: {code!r}. Expected TEZ-XXXXXX")


class InvalidSubscriptionPlanError(DomainError):
    i18n_key = "error_generic"
    def __init__(self, key: str) -> None:
        super().__init__(f"Unknown subscription plan: {key!r}")


class DailyLimitExceededError(DomainError):
    i18n_key = "limit_reached"
    def __init__(self, used: int, limit: int) -> None:
        self.used = used
        self.limit = limit
        super().__init__(f"Daily limit exceeded: {used}/{limit}")


class UserBannedError(DomainError):
    i18n_key = "error_banned"
    def __init__(self, user_id: int) -> None:
        self.user_id = user_id
        super().__init__(f"User {user_id} is banned")
