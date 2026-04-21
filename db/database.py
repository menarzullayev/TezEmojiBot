import importlib
import sys

_database = importlib.import_module("tezemoji.infrastructure.db.database")
sys.modules[__name__] = _database
