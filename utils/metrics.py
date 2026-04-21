import importlib
import sys

_metrics = importlib.import_module("tezemoji.infrastructure.observability.metrics")
sys.modules[__name__] = _metrics
