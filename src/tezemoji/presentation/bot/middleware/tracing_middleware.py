from __future__ import annotations

"""Distributed tracing middleware — span per message/callback."""

import time
from typing import Awaitable, Callable
from typing import Dict, Optional, Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User
from opentelemetry import trace

from tezemoji.infrastructure.observability.metrics import (
    handler_duration_seconds,
    handler_errors_total,
)


class TracingMiddleware(BaseMiddleware):
    """Wrap each handler in span. Capture user_id, handler name, latency."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        tracer = trace.get_tracer(__name__)
        user: Optional[User] = getattr(event, "from_user", None)
        user_id = user.id if user else None

        # Span name — handler or event type
        span_name = handler.__name__ if hasattr(handler, "__name__") else "handler"
        attrs = {"user_id": str(user_id), "event_type": event.__class__.__name__}

        start = time.perf_counter()
        status = "ok"
        try:
            with tracer.start_as_current_span(span_name, attributes=attrs) as span:
                result = await handler(event, data)
                span.set_attribute("status", "ok")
                return result
        except Exception as exc:
            status = "error"
            handler_errors_total.labels(handler=span_name, error_type=type(exc).__name__).inc()
            raise
        finally:
            elapsed = time.perf_counter() - start
            handler_duration_seconds.labels(handler=span_name, status=status).observe(elapsed)
