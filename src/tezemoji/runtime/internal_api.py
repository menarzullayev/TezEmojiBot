from __future__ import annotations

import asyncio

import structlog
from aiohttp import web

from tezemoji.config import settings as config
from tezemoji.infrastructure.db.core import get_pool
from tezemoji.infrastructure.db.database import init_db
from tezemoji.infrastructure.observability.metrics import (
    get_metrics_response,
    refresh_user_count,
    update_component_health,
)
from tezemoji.infrastructure.observability.tracing import init_tracing

logger = structlog.get_logger(__name__)

INTERNAL_HOST = config.INTERNAL_API_HOST
INTERNAL_PORT = config.INTERNAL_API_PORT


async def handle_metrics(_request: web.Request) -> web.Response:
    await refresh_user_count()
    # Update readiness on every scrape so Prometheus always sees current state
    db_ok = get_pool() is not None
    redis_ok = False
    try:
        await config.redis_client.ping()
        redis_ok = True
    except Exception:
        pass
    update_component_health(db_ok=db_ok, redis_ok=redis_ok)
    body, _ = get_metrics_response()
    return web.Response(
        body=body,
        content_type="text/plain",
        charset="utf-8",
        headers={"X-Content-Type-Options": "nosniff"},
    )


async def handle_ping(_request: web.Request) -> web.Response:
    return web.json_response({"status": "pong"}, status=200)


async def handle_health(_request: web.Request) -> web.Response:
    db_ok = get_pool() is not None
    redis_ok = False
    try:
        await config.redis_client.ping()
        redis_ok = True
    except Exception:
        pass
    update_component_health(db_ok=db_ok, redis_ok=redis_ok)
    status = 200 if (db_ok and redis_ok) else 503
    return web.json_response(
        {"status": "ok" if status == 200 else "degraded", "db": db_ok, "redis": redis_ok},
        status=status,
    )


async def handle_ready(_request: web.Request) -> web.Response:
    db_ok = get_pool() is not None
    redis_ok = False
    try:
        await config.redis_client.ping()
        redis_ok = True
    except Exception:
        pass
    update_component_health(db_ok=db_ok, redis_ok=redis_ok)
    ready = db_ok and redis_ok
    return web.json_response(
        {
            "ready": ready,
            "version": config.SERVICE_VERSION,
            "components": {"db": db_ok, "redis": redis_ok},
        },
        status=200 if ready else 503,
    )


def create_internal_app() -> web.Application:
    app = web.Application()
    app.router.add_get("/ping", handle_ping)
    app.router.add_get("/metrics", handle_metrics)
    app.router.add_get("/health", handle_health)
    app.router.add_get("/ready", handle_ready)
    return app


async def run_internal_server() -> web.AppRunner:
    runner = web.AppRunner(create_internal_app())
    await runner.setup()
    site = web.TCPSite(runner, INTERNAL_HOST, INTERNAL_PORT)
    await site.start()
    logger.info(
        "internal_server_listening",
        internal_host=INTERNAL_HOST,
        internal_port=INTERNAL_PORT,
    )
    return runner


async def serve_internal_api() -> None:
    init_tracing(service_name=config.OTEL_INTERNAL_SERVICE_NAME)
    await init_db()
    runner = await run_internal_server()
    stop_event = asyncio.Event()
    try:
        await stop_event.wait()
    finally:
        await runner.cleanup()
