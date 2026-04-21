import importlib
import sys

_tasks = importlib.import_module("tezemoji.runtime.tasks")
sys.modules[__name__] = _tasks
