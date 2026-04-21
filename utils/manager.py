import importlib
import sys

_manager = importlib.import_module("tezemoji.modules.shared.manager")
sys.modules[__name__] = _manager
