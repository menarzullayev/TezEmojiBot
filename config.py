import importlib
import sys

_settings = importlib.import_module("tezemoji.config.settings")
sys.modules[__name__] = _settings
