from __future__ import annotations

"""Domain exceptions — business rule violations, not infrastructure errors."""


class DomainError(Exception):
    """Base for all domain errors."""


class InvalidLanguageError(DomainError):
    def __init__(self, code: str) -> None:
        super().__init__(f"Unsupported language: {code!r}")


class InvalidFormatError(DomainError):
    def __init__(self, fmt: str) -> None:
        super().__init__(f"Unsupported format: {fmt!r}")


class InvalidPromoCodeError(DomainError):
    def __init__(self, code: str) -> None:
        super().__init__(f"Promo code format invalid: {code!r}. Expected TEZ-XXXXXX")


class InvalidSubscriptionPlanError(DomainError):
    def __init__(self, key: str) -> None:
        super().__init__(f"Unknown subscription plan: {key!r}")


class DailyLimitExceededError(DomainError):
    def __init__(self, used: int, limit: int) -> None:
        self.used = used
        self.limit = limit
        super().__init__(f"Daily limit exceeded: {used}/{limit}")


class UserBannedError(DomainError):
    def __init__(self, user_id: int) -> None:
        self.user_id = user_id
        super().__init__(f"User {user_id} is banned")
