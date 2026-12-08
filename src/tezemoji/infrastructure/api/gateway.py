from __future__ import annotations

"""API Gateway — versioned public HTTP API."""


import asyncio

import structlog
from aiohttp import web

from tezemoji.infrastructure.api.middleware import (
    auth_middleware,
    rate_limit_middleware,
    request_id_middleware,
)
from tezemoji.infrastructure.api.v1 import routes as v1
from tezemoji.infrastructure.api.v2 import routes as v2

logger = structlog.get_logger(__name__)

GATEWAY_HOST = "0.0.0.0"
GATEWAY_PORT = 8080


def create_gateway_app() -> web.Application:
    app = web.Application(
        middlewares=[
            request_id_middleware,
            auth_middleware,
            rate_limit_middleware,
        ]
    )

    v1.add_routes(app.router)
    v2.add_routes(app.router)

    # Root redirect → v2 health
    async def root(_r: web.Request) -> web.Response:
        raise web.HTTPFound("/api/v2/health")

    app.router.add_get("/", root)

    return app


async def run_gateway() -> web.AppRunner:
    runner = web.AppRunner(create_gateway_app())
    await runner.setup()
    site = web.TCPSite(runner, GATEWAY_HOST, GATEWAY_PORT)
    await site.start()
    logger.info("api_gateway_running", gateway_host=GATEWAY_HOST, gateway_port=GATEWAY_PORT)
    logger.info("api_gateway_v1_routes")
    logger.info("api_gateway_v2_routes")
    return runner


async def serve_gateway_standalone() -> None:
    """Entrypoint for running the gateway as a standalone process."""
    from tezemoji.infrastructure.db.database import init_db

    await init_db()
    runner = await run_gateway()
    stop = asyncio.Event()
    try:
        await stop.wait()
    finally:
        await runner.cleanup()
