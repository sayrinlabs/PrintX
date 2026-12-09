# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Driver registry. Built-in drivers are registered here; third parties can add drivers by

  * installing a package that exposes an entry point in the group ``printx.drivers``, or
  * dropping a ``.py`` file into ``~/.printx/drivers/`` that defines ``DRIVERS = [MyDriver]``.
"""
from __future__ import annotations

import importlib.util
import sys
import traceback
from pathlib import Path

from .base import (PrinterCaps, PrinterDriver, PrinterError, PrinterInfo, PrinterStatus,  # noqa: F401
                   PrintOptions)

DRIVERS: dict = {}          # id -> driver class
LOAD_ERRORS: list = []      # human readable plugin load problems


def register(cls) -> type:
    DRIVERS[cls.id] = cls
    return cls


def user_driver_dir() -> Path:
    return Path.home() / ".printx" / "drivers"


def load_all(allow_user: bool = False) -> dict:
    """Register built-in and pip-installed drivers. Drop-in files from ~/.printx/drivers are Python code,
    so they are only loaded when the user enabled them (Settings > Drivers)."""
    DRIVERS.clear()
    LOAD_ERRORS.clear()
    from . import niimbot, virtual
    for mod in (niimbot, virtual):
        for cls in mod.DRIVERS:
            register(cls)
    try:                                                    # pip-installed plugins
        from importlib.metadata import entry_points
        eps = entry_points()
        group = eps.select(group="printx.drivers") if hasattr(eps, "select") else eps.get("printx.drivers", [])
        for ep in group:
            try:
                obj = ep.load()
                for cls in (obj if isinstance(obj, (list, tuple)) else [obj]):
                    register(cls)
            except Exception as e:
                LOAD_ERRORS.append(f"{ep.name}: {e}")
    except Exception:
        LOAD_ERRORS.append(traceback.format_exc(limit=1))
    d = user_driver_dir()                                   # drop-in files (opt-in)
    if allow_user and d.is_dir():
        for f in sorted(d.glob("*.py")):
            try:
                spec = importlib.util.spec_from_file_location(f"printx_user_{f.stem}", f)
                mod = importlib.util.module_from_spec(spec)
                sys.modules[spec.name] = mod
                spec.loader.exec_module(mod)
                for cls in getattr(mod, "DRIVERS", []):
                    register(cls)
            except Exception as e:
                LOAD_ERRORS.append(f"{f.name}: {e}")
    return DRIVERS
