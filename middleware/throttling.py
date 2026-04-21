import importlib
import sys

_throttling = importlib.import_module("tezemoji.presentation.bot.middleware.throttling")
sys.modules[__name__] = _throttling
