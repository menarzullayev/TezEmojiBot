from __future__ import annotations

"""API Gateway middleware: Request-ID, Auth, Rate-Limit."""


import time
import uuid
from collections import defaultdict
from collections.abc import Awaitable, Callable

import structlog
from aiohttp import web

logger = structlog.get_logger(__name__)

Handler = Callable[[web.Request], Awaitable[web.StreamResponse]]

# Typed request keys (aiohttp: RequestKey for request-level data; AppKey is for Application).
REQUEST_ID_KEY = web.RequestKey("request_id", str)
START_TIME_KEY = web.RequestKey("start_time", float)

# Routes that require no API key
_PUBLIC_PATHS = {"/api/v1/health", "/api/v2/health"}


@web.middleware
async def request_id_middleware(request: web.Request, handler: Handler) -> web.StreamResponse:
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request[REQUEST_ID_KEY] = request_id
    request[START_TIME_KEY] = time.monotonic()
    response = await handler(request)
    response.headers["X-Request-ID"] = request_id
    elapsed_ms = round((time.monotonic() - request[START_TIME_KEY]) * 1000, 1)
    logger.debug(
        "api_request",
        method=request.method,
        path=request.path,
        response_status=response.status,
        elapsed_ms=elapsed_ms,
        request_id=request_id,
    )
    return response


@web.middleware
async def auth_middleware(request: web.Request, handler: Handler) -> web.StreamResponse:
    if request.path in _PUBLIC_PATHS or request.method == "OPTIONS":
        return await handler(request)

    from tezemoji.config import settings as config

    expected = getattr(config, "API_KEY", "")
    if not expected:
        # API key not configured — allow all (dev mode)
        return await handler(request)

    provided = request.headers.get("X-API-Key", "")
    if provided != expected:
        return web.json_response(
            {"error": "Unauthorized", "request_id": request.get(REQUEST_ID_KEY, "")},
            status=401,
        )
    return await handler(request)


# Simple in-process rate limiter (per IP, per minute)
_rate_counters: dict[str, list[float]] = defaultdict(list)
_RATE_LIMIT = 60  # max requests
_RATE_WINDOW = 60.0  # per second window


@web.middleware
async def rate_limit_middleware(request: web.Request, handler: Handler) -> web.StreamResponse:
    ip = request.headers.get("X-Forwarded-For", request.remote or "unknown").split(",")[0].strip()
    now = time.monotonic()

    hits = _rate_counters[ip]
    # Evict old entries outside the window
    _rate_counters[ip] = [t for t in hits if now - t < _RATE_WINDOW]

    if len(_rate_counters[ip]) >= _RATE_LIMIT:
        return web.json_response(
            {
                "error": "Rate limit exceeded",
                "limit": _RATE_LIMIT,
                "window_seconds": int(_RATE_WINDOW),
                "request_id": request.get(REQUEST_ID_KEY, ""),
            },
            status=429,
            headers={"Retry-After": str(int(_RATE_WINDOW))},
        )

    _rate_counters[ip].append(now)
    return await handler(request)
