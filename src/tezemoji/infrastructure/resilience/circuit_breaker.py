from __future__ import annotations

"""Circuit breaker + exponential backoff retry pattern."""

import asyncio
import inspect
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from functools import wraps
from typing import Any

import structlog

from .exceptions import CircuitBreakerOpenError, RetryExhaustedError, TransientError

logger = structlog.get_logger(__name__)


class BreakerState(Enum):
    CLOSED = "closed"  # Normal — accept calls
    OPEN = "open"  # Failing — reject calls
    HALF_OPEN = "half_open"  # Testing — allow 1 call


@dataclass
class BreakerConfig:
    failure_threshold: int = 5  # Failures before open
    recovery_timeout: float = 60.0  # Seconds before half-open
    success_threshold: int = 2  # Successes in half-open before closed
    expected_exception: type = Exception


class CircuitBreaker:
    """Simple stateful circuit breaker."""

    def __init__(self, name: str, config: BreakerConfig):
        self.name = name
        self.config = config
        self.state = BreakerState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = 0.0

    def can_execute(self) -> bool:
        """Check if call allowed. Transition state if needed."""
        if self.state == BreakerState.CLOSED:
            return True

        if self.state == BreakerState.OPEN:
            elapsed = time.time() - self.last_failure_time
            if elapsed >= self.config.recovery_timeout:
                self.state = BreakerState.HALF_OPEN
                self.success_count = 0
                logger.info("circuit_breaker_half_open", name=self.name)
                return True
            else:
                return False

        if self.state == BreakerState.HALF_OPEN:
            return True

        return False

    def record_success(self) -> None:
        """Success — move toward closed."""
        self.failure_count = 0
        if self.state == BreakerState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= self.config.success_threshold:
                self.state = BreakerState.CLOSED
                logger.info("circuit_breaker_closed", name=self.name)
        elif self.state == BreakerState.CLOSED:
            self.success_count = 0

    def record_failure(self) -> None:
        """Failure — move toward open."""
        self.last_failure_time = time.time()
        self.failure_count += 1
        self.success_count = 0

        if self.state == BreakerState.HALF_OPEN:
            self.state = BreakerState.OPEN
            logger.warning("circuit_breaker_reopened_test_failed", name=self.name)
        elif (
            self.state == BreakerState.CLOSED
            and self.failure_count >= self.config.failure_threshold
        ):
            self.state = BreakerState.OPEN
            logger.warning(
                "circuit_breaker_opened",
                name=self.name,
                failure_count=self.failure_count,
            )

    def retry_after(self) -> float | None:
        if self.state == BreakerState.OPEN:
            elapsed = time.time() - self.last_failure_time
            remaining = self.config.recovery_timeout - elapsed
            return max(0, remaining)
        return None


# Global breakers registry
_breakers: dict[str, CircuitBreaker] = {}


def get_breaker(name: str, config: BreakerConfig | None = None) -> CircuitBreaker:
    if name not in _breakers:
        _breakers[name] = CircuitBreaker(name, config or BreakerConfig())
    return _breakers[name]


def with_circuit_breaker(
    name: str,
    failure_threshold: int = 5,
    recovery_timeout: float = 60.0,
    retries: int = 3,
    backoff_factor: float = 2.0,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator: circuit breaker + exponential backoff retries."""

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        config = BreakerConfig(
            failure_threshold=failure_threshold,
            recovery_timeout=recovery_timeout,
        )
        breaker = get_breaker(name, config)

        @wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            if not breaker.can_execute():
                raise CircuitBreakerOpenError(name, breaker.retry_after())

            last_error = None
            for attempt in range(1, retries + 1):
                try:
                    result = await func(*args, **kwargs)
                    breaker.record_success()
                    return result
                except TransientError as e:
                    last_error = e
                    if attempt < retries:
                        wait = backoff_factor ** (attempt - 1)
                        logger.debug(
                            "retry_attempt_failed",
                            name=name,
                            attempt=attempt,
                            retries=retries,
                            retry_in_s=wait,
                        )
                        await asyncio.sleep(wait)
                    continue
                except Exception:
                    breaker.record_failure()
                    raise

            breaker.record_failure()
            raise RetryExhaustedError(name, retries, last_error)

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            if not breaker.can_execute():
                raise CircuitBreakerOpenError(name, breaker.retry_after())

            last_error = None
            for attempt in range(1, retries + 1):
                try:
                    result = func(*args, **kwargs)
                    breaker.record_success()
                    return result
                except TransientError as e:
                    last_error = e
                    if attempt < retries:
                        wait = backoff_factor ** (attempt - 1)
                        logger.debug(
                            "retry_attempt_failed",
                            name=name,
                            attempt=attempt,
                            retries=retries,
                            retry_in_s=wait,
                        )
                        time.sleep(wait)
                    continue
                except Exception:
                    breaker.record_failure()
                    raise

            breaker.record_failure()
            raise RetryExhaustedError(name, retries, last_error)

        return async_wrapper if inspect.iscoroutinefunction(func) else sync_wrapper

    return decorator
