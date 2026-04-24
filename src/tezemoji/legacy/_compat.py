from __future__ import annotations

import importlib
import sys
import warnings


def load_legacy_module(legacy_name: str, canonical_name: str) -> None:
    warnings.warn(
        f"{legacy_name} is deprecated; import {canonical_name} instead.",
        DeprecationWarning,
        stacklevel=2,
    )
    module = importlib.import_module(canonical_name)
    sys.modules[legacy_name] = module

