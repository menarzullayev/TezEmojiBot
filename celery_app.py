import importlib
import sys

_celery_app = importlib.import_module("tezemoji.infrastructure.queue.celery_app")
sys.modules[__name__] = _celery_app
