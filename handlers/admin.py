import importlib
import sys

_admin = importlib.import_module("tezemoji.presentation.bot.handlers.admin")
sys.modules[__name__] = _admin
