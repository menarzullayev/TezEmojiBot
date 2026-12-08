from __future__ import annotations

from unittest.mock import patch


def test_cli_run_bot_dispatches() -> None:
    from tezemoji import cli

    with patch("tezemoji.cli.run_bot") as mock_run:
        assert cli.main(["run-bot"]) == 0
    mock_run.assert_called_once_with()


def test_cli_run_api_dispatches() -> None:
    from tezemoji import cli

    with patch("tezemoji.cli.run_api") as mock_run:
        assert cli.main(["run-api"]) == 0
    mock_run.assert_called_once_with()


def test_cli_run_worker_dispatches_loglevel() -> None:
    from tezemoji import cli

    with patch("tezemoji.cli.run_worker") as mock_run:
        assert cli.main(["run-worker", "--loglevel", "warning"]) == 0
    mock_run.assert_called_once_with("warning")


def test_cli_run_beat_dispatches_loglevel() -> None:
    from tezemoji import cli

    with patch("tezemoji.cli.run_beat") as mock_run:
        assert cli.main(["run-beat", "--loglevel", "debug"]) == 0
    mock_run.assert_called_once_with("debug")


def test_run_worker_uses_worker_main() -> None:
    from tezemoji import cli
    from tezemoji.infrastructure.queue.celery_app import app

    with (
        patch("tezemoji.infrastructure.observability.logger.setup_logger"),
        patch.object(app, "worker_main") as mock_worker_main,
    ):
        cli.run_worker("warning")

    mock_worker_main.assert_called_once_with(["worker", "--loglevel=warning"])


def test_run_beat_uses_app_start() -> None:
    from tezemoji import cli
    from tezemoji.infrastructure.queue.celery_app import app

    with (
        patch("tezemoji.infrastructure.observability.logger.setup_logger"),
        patch.object(app, "start") as mock_start,
    ):
        cli.run_beat("debug")

    mock_start.assert_called_once_with(["beat", "--loglevel=debug"])
