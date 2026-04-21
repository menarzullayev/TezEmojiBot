import importlib
import sys

_limits = importlib.import_module("tezemoji.modules.premium.application.limits")
sys.modules[__name__] = _limits
