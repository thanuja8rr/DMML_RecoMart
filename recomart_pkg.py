"""
Helpers for loading numbered package folders.

Python syntax forbids ``from 002_storage import ...`` (names cannot start
with a digit), but ``importlib`` / ``python -m 002_storage...`` work fine.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any


def load(module_path: str) -> Any:
    """Import a module by dotted path, e.g. ``002_storage.local_data_lake``."""
    return import_module(module_path)


def attr(module_path: str, name: str) -> Any:
    """Import ``name`` from ``module_path``."""
    return getattr(import_module(module_path), name)
