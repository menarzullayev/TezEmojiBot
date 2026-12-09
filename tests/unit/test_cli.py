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


def test_cli_has_no_run_beat_command() -> None:
    """Negative: Celery beat is gone; the arq cron runs inside the worker."""
    import pytest

    from tezemoji import cli

    with pytest.raises(SystemExit) as excinfo:
        cli.main(["run-beat"])
    assert excinfo.value.code == 2


def test_run_worker_runs_arq_worker_settings() -> None:
    from tezemoji import cli
    from tezemoji.runtime.arq_worker import WorkerSettings

    with (
        patch("tezemoji.infrastructure.observability.logger.setup_logger"),
        patch("tezemoji.infrastructure.observability.sentry.init_sentry"),
        patch("arq.worker.run_worker") as mock_run_worker,
    ):
        cli.run_worker("warning")

    mock_run_worker.assert_called_once_with(WorkerSettings)


def test_run_worker_sets_arq_log_level() -> None:
    import logging

    from tezemoji import cli

    with (
        patch("tezemoji.infrastructure.observability.logger.setup_logger"),
        patch("tezemoji.infrastructure.observability.sentry.init_sentry"),
        patch("arq.worker.run_worker"),
    ):
        cli.run_worker("debug")

    assert logging.getLogger("arq").level == logging.DEBUG


def test_run_worker_initialises_sentry() -> None:
    """The arq worker reports errors to Sentry, as the removed Celery worker did."""
    from tezemoji import cli

    with (
        patch("tezemoji.infrastructure.observability.logger.setup_logger"),
        patch("tezemoji.infrastructure.observability.sentry.init_sentry") as mock_sentry,
        patch("arq.worker.run_worker"),
    ):
        cli.run_worker("info")
    mock_sentry.assert_called_once_with()
