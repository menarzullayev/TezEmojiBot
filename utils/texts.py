import importlib
import sys

_texts = importlib.import_module("tezemoji.modules.shared.texts")
sys.modules[__name__] = _texts
