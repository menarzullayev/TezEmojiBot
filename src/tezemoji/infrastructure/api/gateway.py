from __future__ import annotations
from typing import Optional, Union
"""API Gateway — versioned public HTTP API."""


import asyncio

from aiohttp import web
from loguru import logger

from tezemoji.infrastructure.api.middleware import (
    auth_middleware,
    rate_limit_middleware,
    request_id_middleware,
)
from tezemoji.infrastructure.api.v1 import routes as v1
from tezemoji.infrastructure.api.v2 import routes as v2

GATEWAY_HOST = "0.0.0.0"
GATEWAY_PORT = 8080


def create_gateway_app() -> web.Application:
    app = web.Application(middlewares=[
        request_id_middleware,
        auth_middleware,
        rate_limit_middleware,
    ])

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
    logger.info("API Gateway running: http://{}:{}", GATEWAY_HOST, GATEWAY_PORT)
    logger.info("  v1: /api/v1/{{health,stats,users/<id>,bot}}")
    logger.info("  v2: /api/v2/{{health,stats,users/<id>}}")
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
