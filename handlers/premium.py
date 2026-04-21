import importlib
import sys

_premium = importlib.import_module("tezemoji.presentation.bot.handlers.premium")
sys.modules[__name__] = _premium
