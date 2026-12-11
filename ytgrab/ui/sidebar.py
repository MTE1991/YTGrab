"""Sidebar: login banner, menu-style nav, blinking cursor, phosphor toggle."""
from __future__ import annotations

from PyQt5.QtCore import QTimer, Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from .. import __version__
from . import theme
from .theme import PALETTES

# (page key, menu label) — no icons; the terminal has no icons
NAV = [
    ("home", "home"),
    ("history", "history"),
    ("settings", "settings"),
    ("about", "about"),
]


class Sidebar(QWidget):
    theme_toggled = pyqtSignal()

    def __init__(self, nav_handler, theme_handler, version: str = ""):
        super().__init__()
        self._nav_handler = nav_handler
        self._theme_handler = theme_handler
        self._buttons = {}
        self.setFixedWidth(theme.sp(200))
        self.setObjectName("sidebar")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(theme.sp(16), theme.sp(18), theme.sp(16), theme.sp(14))
        lay.setSpacing(0)

        # ---- login banner
        name = QLabel("ytgrab")
        name.setObjectName("h1")
        ver = QLabel(f"v{version or __version__}")
        ver.setObjectName("comment")
        lay.addWidget(name)
        lay.addWidget(ver)
        lay.addSpacing(theme.sp(18))

        # ---- $ menu  with the blinking block cursor inline
        prompt_row = QHBoxLayout()
        prompt_row.setContentsMargins(0, 0, 0, 0)
        prompt_row.setSpacing(theme.sp(6))
        prompt = QLabel("$ menu")
        prompt.setObjectName("comment")
        self.cursor = QLabel("█")
        self.cursor.setObjectName("bright")
        prompt_row.addWidget(prompt)
        prompt_row.addWidget(self.cursor)
        prompt_row.addStretch(1)
        lay.addLayout(prompt_row)
        self._cursor_on = True
        self._blink = QTimer(self)
        self._blink.timeout.connect(self._toggle_cursor)
        self._blink.start(530)
        lay.addSpacing(theme.sp(6))

        # ---- nav
        for key, label in NAV:
            b = QPushButton(label)
            b.setObjectName("navBtn")
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(theme.sp(30))
            b.clicked.connect(lambda *_, k=key: self._nav(k))
            self._buttons[key] = b
            lay.addWidget(b)
        lay.addStretch(1)

        # ---- phosphor toggle, under a hairline rule
        rule = QFrame()
        rule.setObjectName("rule")
        lay.addWidget(rule)
        lay.addSpacing(theme.sp(12))
        self.theme_btn = QPushButton("phosphor: green")
        self.theme_btn.setObjectName("ghostBtn")
        self.theme_btn.setCursor(Qt.PointingHandCursor)
        self.theme_btn.setFixedHeight(theme.sp(30))
        self.theme_btn.clicked.connect(self._on_theme)
        lay.addWidget(self.theme_btn)

    # ------------------------------------------------------------------
    def _toggle_cursor(self) -> None:
        self._cursor_on = not self._cursor_on
        self.cursor.setText("█" if self._cursor_on else " ")

    def _on_theme(self) -> None:
        self._theme_handler()
        self.theme_toggled.emit()

    def set_active(self, key: str) -> None:
        for k, b in self._buttons.items():
            on = k == key
            b.setProperty("active", on)
            b.setText(("> " if on else "  ") + dict(NAV)[k])
            b.style().unpolish(b)
            b.style().polish(b)

    def _nav(self, key: str) -> None:
        self.set_active(key)
        self._nav_handler(key)

    def set_theme_label(self, theme: str) -> None:
        p = PALETTES.get(theme, next(iter(PALETTES.values())))
        self.theme_btn.setText(f"phosphor: {p['name']}")
