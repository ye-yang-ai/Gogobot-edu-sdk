"""
Top-level import shim for local repository usage.

This allows `import aidog_sdk` to work when running scripts from the
workspace root (where this directory is on `sys.path`).
"""

import importlib as _importlib
import sys as _sys

from .aidog_sdk import *  # noqa: F401,F403
from .aidog_sdk import __all__ as __all__  # re-export public symbols
from .aidog_sdk import __version__ as __version__

for _module_name in ("actions", "dog", "dev_pc_ws", "_ble"):
    _module = _importlib.import_module(
        f"{__name__}.aidog_sdk.{_module_name}"
    )
    _sys.modules[f"{__name__}.{_module_name}"] = _module
    globals()[_module_name] = _module

del _importlib, _sys, _module_name, _module

