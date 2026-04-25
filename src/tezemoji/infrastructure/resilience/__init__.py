from __future__ import annotations
from typing import Optional, Union

"""Resilience patterns — circuit breaker, retries, fallbacks."""

from .circuit_breaker import BreakerState, CircuitBreaker, get_breaker, with_circuit_breaker
from .exceptions import (
    CircuitBreakerOpenError,
    ResilienceError,
    RetryExhaustedError,
    TransientError,
)

__all__ = [
    "BreakerState",
    "CircuitBreaker",
    "CircuitBreakerOpenError",
    "ResilienceError",
    "RetryExhaustedError",
    "TransientError",
    "get_breaker",
    "with_circuit_breaker",
]
