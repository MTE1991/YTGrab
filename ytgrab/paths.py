"""Filesystem locations used by the app.

All persistent state (config, history) lives in a single application-data
directory.  It defaults to ``~/.ytgrab`` but can be relocated with the
``YTGRAB_HOME`` environment variable — this keeps automated tests hermetic
instead of touching the developer's real profile.
"""
from __future__ import annotations

import os
from pathlib import Path


def app_home() -> Path:
    """Return (and create) the application data directory."""
    override = os.environ.get("YTGRAB_HOME")
    base = Path(override) if override else Path.home() / ".ytgrab"
    base.mkdir(parents=True, exist_ok=True)
    return base


CONFIG_FILE = None  # resolved lazily so tests can set YTGRAB_HOME at import


def config_file() -> Path:
    return app_home() / "config.json"


def history_file() -> Path:
    return app_home() / "history.json"


def default_download_dir() -> Path:
    return Path.home() / "Downloads" / "YTGrab"
