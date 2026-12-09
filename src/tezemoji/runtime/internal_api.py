from __future__ import annotations

import asyncio

import structlog
from aiohttp import web

from tezemoji.config import settings as config
from tezemoji.infrastructure.db.database import init_db
from tezemoji.infrastructure.observability.metrics import (
    get_metrics_response,
    refresh_user_count,
    update_component_health,
)
from tezemoji.infrastructure.observability.readiness import readiness

logger = structlog.get_logger(__name__)

INTERNAL_HOST = config.INTERNAL_API_HOST
INTERNAL_PORT = config.INTERNAL_API_PORT


async def handle_metrics(_request: web.Request) -> web.Response:
    await refresh_user_count()
    ready = await readiness(telegram=True)
    update_component_health(db_ok=ready.db, redis_ok=ready.redis)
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
    state = await readiness(telegram=False)
    update_component_health(db_ok=state.db, redis_ok=state.redis)
    ok = state.db and state.redis
    return web.json_response(
        {"status": "ok" if ok else "degraded", "db": state.db, "redis": state.redis},
        status=200 if ok else 503,
    )


async def handle_ready(_request: web.Request) -> web.Response:
    state = await readiness(telegram=True)
    update_component_health(db_ok=state.db, redis_ok=state.redis)
    return web.json_response(
        {
            "ready": state.ready,
            "version": config.SERVICE_VERSION,
            "components": {
                "db": state.db,
                "redis": state.redis,
                "telegram": state.telegram,
            },
        },
        status=200 if state.ready else 503,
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
    await init_db()
    runner = await run_internal_server()
    stop_event = asyncio.Event()
    try:
        await stop_event.wait()
    finally:
        await runner.cleanup()
