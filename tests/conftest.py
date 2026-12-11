"""Shared fixtures: hermetic YTGRAB_HOME, offscreen Qt, tmp folders."""
from __future__ import annotations

import os

import pytest

# headless Qt before any widget import
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# keep app data out of the developer's real profile
_HERME = None


@pytest.fixture(autouse=True)
def _hermetic_home(tmp_path, monkeypatch):
    home = tmp_path / "ytgrab-home"
    home.mkdir()
    monkeypatch.setenv("YTGRAB_HOME", str(home))
    yield home


@pytest.fixture(scope="session")
def qapp():
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


@pytest.fixture
def anyio_backend():
    return "asyncio"
