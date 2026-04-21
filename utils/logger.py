import importlib
import sys

_logger = importlib.import_module("tezemoji.infrastructure.observability.logger")
sys.modules[__name__] = _logger
