import asyncio

from loguru import logger

from tezemoji.runtime.internal_api import serve_internal_api


if __name__ == "__main__":
    try:
        asyncio.run(serve_internal_api())
    except KeyboardInterrupt:
        logger.info("Internal API stopped")

