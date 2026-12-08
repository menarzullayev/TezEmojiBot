"""The CLI loads from the installed package, not from the repository root (PR2a, shim removed)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def test_cli_help_runs_from_outside_repo(tmp_path: Path) -> None:
    # cwd outside the repository and no settings env: --help must not read settings.
    env = {k: v for k, v in os.environ.items() if k not in ("BOT_TOKEN", "POSTGRES_DSN")}
    result = subprocess.run(
        [sys.executable, "-m", "tezemoji.cli", "--help"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "usage" in result.stdout.lower()
