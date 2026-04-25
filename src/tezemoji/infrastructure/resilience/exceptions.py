from __future__ import annotations
from typing import Optional, Union

"""Resilience-specific exceptions."""


class ResilienceError(Exception):
    """Base for resilience failures."""


class CircuitBreakerOpenError(ResilienceError):
    """Circuit breaker open — service unavailable, skip call."""
    def __init__(self, service: str, retry_after: Optional[float] = None):
        self.service = service
        self.retry_after = retry_after
        super().__init__(f"Circuit breaker open for {service}. Retry after {retry_after}s")


class RetryExhaustedError(ResilienceError):
    """All retries exhausted."""
    def __init__(self, operation: str, attempts: int, last_error: Optional[Exception] = None):
        self.operation = operation
        self.attempts = attempts
        self.last_error = last_error
        super().__init__(f"{operation} failed after {attempts} attempts: {last_error}")


class TransientError(ResilienceError):
    """Transient error — will retry."""
    pass
