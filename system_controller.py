"""Compatibility shim for the legacy root-level SystemController import.

The implementation lives in tools.system_controller. Keeping this shim allows
assistant_with_brain.py and older service modules to import it consistently.
"""
from tools.system_controller import SystemController

__all__ = ["SystemController"]
