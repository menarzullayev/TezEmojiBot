from __future__ import annotations
from typing import Optional, Union

"""Pure Domain layer — no infrastructure, no framework imports.

Dependency rule: domain/ → stdlib only.
Everything else depends on domain; domain depends on nothing.
"""
