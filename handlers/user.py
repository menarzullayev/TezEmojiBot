import importlib
import sys

_user = importlib.import_module("tezemoji.presentation.bot.handlers.user")
sys.modules[__name__] = _user
