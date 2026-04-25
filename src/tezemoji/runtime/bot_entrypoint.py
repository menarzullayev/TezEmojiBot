from __future__ import annotations
from typing import Optional, Union
"""Bot polling process — standalone entrypoint.

Usage:
    python -m tezemoji.runtime.bot_entrypoint
    # or via Docker:
    CMD ["python3", "-m", "tezemoji.runtime.bot_entrypoint"]
"""


from tezemoji.runtime.bot_app import run

if __name__ == "__main__":
    run()
