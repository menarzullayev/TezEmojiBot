from __future__ import annotations

import argparse
import asyncio
from collections.abc import Sequence

import structlog

# Runtime modules are imported inside each command: they read settings at import time,
# so `--help` must not need BOT_TOKEN / POSTGRES_DSN.
logger = structlog.get_logger(__name__)


def run_bot() -> None:
    """Run the Telegram bot polling process."""
    from tezemoji.runtime.bot_app import run as run_bot_runtime

    run_bot_runtime()


def run_worker(loglevel: str = "info") -> None:
    """Run the Celery worker."""
    from tezemoji.infrastructure.observability.logger import setup_logger
    from tezemoji.infrastructure.queue.celery_app import app

    setup_logger()
    app.worker_main(["worker", f"--loglevel={loglevel}"])


def run_beat(loglevel: str = "info") -> None:
    """Run the Celery beat scheduler."""
    from tezemoji.infrastructure.observability.logger import setup_logger
    from tezemoji.infrastructure.queue.celery_app import app

    setup_logger()
    app.start(["beat", f"--loglevel={loglevel}"])


def run_api() -> None:
    """Run the internal API server."""
    from tezemoji.infrastructure.observability.logger import setup_logger
    from tezemoji.runtime.internal_api import serve_internal_api

    try:
        setup_logger()
        asyncio.run(serve_internal_api())
    except KeyboardInterrupt:
        logger.info("internal_api_stopped")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tezemoji",
        description="TezEmojiBot process manager CLI",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("run-bot", help="Run the Telegram bot polling process")
    subparsers.add_parser("run-api", help="Run the internal API service")

    worker_parser = subparsers.add_parser("run-worker", help="Run the Celery worker")
    worker_parser.add_argument("--loglevel", default="info", help="Celery worker log level")

    beat_parser = subparsers.add_parser("run-beat", help="Run the Celery beat scheduler")
    beat_parser.add_argument("--loglevel", default="info", help="Celery beat log level")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.command == "run-bot":
        run_bot()
        return 0
    if args.command == "run-api":
        run_api()
        return 0
    if args.command == "run-worker":
        run_worker(args.loglevel)
        return 0
    if args.command == "run-beat":
        run_beat(args.loglevel)
        return 0

    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
