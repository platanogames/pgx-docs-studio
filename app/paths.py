"""PGX Docs Studio — Central path resolution for dev and frozen (PyInstaller) modes."""

from __future__ import annotations

import sys
from pathlib import Path

IS_FROZEN: bool = getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")

# BUNDLE_DIR: where read-only resources live (templates, static assets).
# In frozen mode this is the PyInstaller temp extraction folder.
# In dev mode it's the project root (parent of app/).
BUNDLE_DIR: Path = Path(sys._MEIPASS) if IS_FROZEN else Path(__file__).resolve().parent.parent

# APP_DIR: writable directory next to the executable (frozen) or project root (dev).
# Cache, config, Docs, and .env live here.
APP_DIR: Path = Path(sys.executable).resolve().parent if IS_FROZEN else BUNDLE_DIR

TEMPLATES_DIR: Path = BUNDLE_DIR / "app" / "templates"
STATIC_DIR: Path = BUNDLE_DIR / "app" / "static"
CONFIG_DIR: Path = APP_DIR / ".pgxdocs"
