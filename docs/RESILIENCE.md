# Resilience Patterns — Circuit Breaker + Exponential Backoff

TezEmojiBot transient xatolarga chidamli (`resilience/`):
- **Circuit Breaker** — service ishlamay qolganda request'ni bloklash
- **Exponential Backoff** — o'sib boruvchi kechikish bilan retry
- **State machine** — CLOSED → OPEN → HALF_OPEN → CLOSED

## States

```
CLOSED (normal)
  ↓ failures ≥ threshold
OPEN (reject calls)
  ↓ recovery_timeout passed
HALF_OPEN (test 1 call)
  ├ success → CLOSED
  └ failure → OPEN
```

## Usage

### 1. Basic Decorator

```python
from tezemoji.infrastructure.resilience import with_circuit_breaker, TransientError

@with_circuit_breaker(
    name="telegram_api",
    failure_threshold=5,      # open after 5 failures
    recovery_timeout=60.0,    # try again after 60s
    retries=3,                # retry 3 times
    backoff_factor=2.0,       # 1s, 2s, 4s delay
)
async def send_telegram_message(chat_id, text):
    # Transient errors → retry
    # Fatal errors → propagate immediately
    ...
```

### 2. Handle Errors

Decorator catches `TransientError` → retries. Other exceptions fail immediately.

```python
from tezemoji.infrastructure.resilience import (
    CircuitBreakerOpen,
    RetryExhausted,
    TransientError,
)

try:
    await send_telegram_message(123, "Hello")
except CircuitBreakerOpen as e:
    logger.warning(f"Service down. Retry after {e.retry_after}s")
except RetryExhausted as e:
    logger.error(f"Retries exhausted after {e.attempts} attempts")
except Exception as e:
    logger.error(f"Fatal error: {e}")
```

### 3. Metrics

```promql
# Circuit breaker state (0=closed, 1=half_open, 2=open)
tezemojibot_circuit_breaker_state{service="telegram_api"}

# Retry count
rate(tezemojibot_retries_total{operation="telegram_api", status="success"}[5m])
```

## Predefined Adapters

```python
from tezemoji.infrastructure.resilience.adapters import (
    telegram_breaker,     # Telegram API calls
    db_breaker,           # Database operations
    conversion_breaker,   # Conversion tasks
)

@telegram_breaker
async def send_photo(chat_id, photo):
    ...

@db_breaker
async def save_to_db(data):
    ...

@conversion_breaker
async def convert_format(input_file, format):
    ...
```

## Configuration

| Parameter | Default | Use |
|-----------|---------|-----|
| `failure_threshold` | 5 | Failures before OPEN |
| `recovery_timeout` | 60.0 | Seconds in OPEN before HALF_OPEN |
| `success_threshold` | 2 | Successes in HALF_OPEN before CLOSED |
| `retries` | 3 | Retry attempts |
| `backoff_factor` | 2.0 | Exponential multiplier (1s × 2^n) |

## Examples

### Telegram API Timeout

```
1. Handler calls bot.send_message()
2. Network timeout (TransientError)
3. Decorator retries: wait 1s → try again
4. Still fails: wait 2s → try again
5. Still fails: wait 4s → try again
6. All failed → CircuitBreakerOpen raised
7. Next calls blocked until recovery_timeout
```

### Database Deadlock

```
1. Query executes
2. Deadlock detected (TransientError)
3. Retry with backoff
4. Success → breaker state unchanged
```

## Testing

```bash
pytest tests/unit/test_resilience.py -v
```

10 tests cover:
- State transitions (CLOSED → OPEN → HALF_OPEN → CLOSED)
- Retry with exponential backoff
- Circuit breaker blocking
- Singleton pattern for breakers

## Logs

```
06:25:10 | WARNING | Circuit breaker telegram_api: CLOSED → OPEN (5 failures)
06:26:10 | INFO    | Circuit breaker telegram_api: OPEN → HALF_OPEN (timeout)
06:26:15 | INFO    | Circuit breaker telegram_api: HALF_OPEN → CLOSED (success)
```

## When to Raise TransientError

```python
# DO retry
- ConnectionError, TimeoutError
- HTTP 5xx errors
- "too_many_requests", "service_unavailable"
- DB: deadlock, connection pool, timeout

# DON'T retry
- ValueError, TypeError
- HTTP 4xx errors (client fault)
- SQL syntax errors
```

## Real-world Scenario

1. **Telegram API down** (server maintenance)
   - Handler tries → circuit opens → blocked
   - Log: "Circuit breaker telegram_api: CLOSED → OPEN"
   - User message queued for retry
   - After 60s → half-open → test 1 message
   - Success → closed again

2. **Database deadlock** (high load)
   - Query fails → retry immediately
   - Wait 1s → try again
   - Success → return result

3. **Conversion service overloaded**
   - Task fails → queue retry
   - Exponential backoff (1s, 3s, 9s)
   - All failed → alert ops team
