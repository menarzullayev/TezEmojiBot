from __future__ import annotations

"""Circuit breaker + retry resilience tests."""

from typing import cast

import pytest

from tezemoji.infrastructure.resilience import (
    BreakerState,
    CircuitBreaker,
    RetryExhaustedError,
    TransientError,
    get_breaker,
    with_circuit_breaker,
)
from tezemoji.infrastructure.resilience.circuit_breaker import BreakerConfig


class TestCircuitBreaker:
    def test_closed_state_allows_calls(self):
        config = BreakerConfig(failure_threshold=2)
        breaker = CircuitBreaker("test", config)
        assert breaker.state == BreakerState.CLOSED
        assert breaker.can_execute()

    def test_opens_after_threshold(self):
        config = BreakerConfig(failure_threshold=2)
        breaker = CircuitBreaker("test", config)
        breaker.record_failure()
        breaker.record_failure()
        assert breaker.state == BreakerState.OPEN
        assert not breaker.can_execute()

    def test_half_open_after_timeout(self):
        import time

        config = BreakerConfig(failure_threshold=1, recovery_timeout=0.1)
        breaker = CircuitBreaker("test", config)
        breaker.record_failure()
        assert breaker.state == BreakerState.OPEN
        time.sleep(0.15)
        assert breaker.can_execute()
        assert cast(BreakerState, breaker.state) == BreakerState.HALF_OPEN

    def test_closed_on_success_in_half_open(self):
        import time

        config = BreakerConfig(failure_threshold=1, recovery_timeout=0.1, success_threshold=1)
        breaker = CircuitBreaker("test", config)
        breaker.record_failure()
        time.sleep(0.15)
        breaker.can_execute()  # transition to half-open
        breaker.record_success()
        assert breaker.state == BreakerState.CLOSED


class TestRetryDecorator:
    @pytest.mark.asyncio
    async def test_succeeds_on_first_try(self):
        call_count = 0

        @with_circuit_breaker("test", retries=3)
        async def success():
            nonlocal call_count
            call_count += 1
            return "ok"

        result = await success()
        assert result == "ok"
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_retries_on_transient_error(self):
        call_count = 0

        @with_circuit_breaker("test", retries=3, backoff_factor=0.01)
        async def transient_fail():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise TransientError("network")
            return "ok"

        result = await transient_fail()
        assert result == "ok"
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_exhausts_retries(self):
        @with_circuit_breaker("test", retries=2, backoff_factor=0.01)
        async def always_fail():
            raise TransientError("permanent")

        with pytest.raises(RetryExhaustedError):
            await always_fail()

    @pytest.mark.asyncio
    async def test_circuit_breaker_open_blocks(self):
        config = BreakerConfig(failure_threshold=1)
        breaker = CircuitBreaker("test_manual", config)

        # Manually open the breaker
        breaker.record_failure()
        assert breaker.state == BreakerState.OPEN

        # Trying to execute should fail
        assert not breaker.can_execute()

    def test_get_breaker_singleton(self):
        breaker1 = get_breaker("service_a")
        breaker2 = get_breaker("service_a")
        assert breaker1 is breaker2

    def test_different_services_different_breakers(self):
        breaker1 = get_breaker("service_a")
        breaker2 = get_breaker("service_b")
        assert breaker1 is not breaker2
        assert breaker1.name == "service_a"
        assert breaker2.name == "service_b"
