import importlib
import sys

_processor = importlib.import_module("tezemoji.modules.processing.infrastructure.processor")
sys.modules[__name__] = _processor
