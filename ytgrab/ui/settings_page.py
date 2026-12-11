"""Settings page styled as a unix config file (/etc/ytgrab.conf)."""
from __future__ import annotations

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QAbstractSpinBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QScrollArea, QSpinBox, QVBoxLayout, QWidget, QFrame,
)

from ..config import UI_SCALES, Settings
from . import theme
from .widgets import PillBar, attach_line_menu


class SettingsPage(QWidget):
    save_requested = pyqtSignal(object)
    folder_open_requested = pyqtSignal()

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self._build()

    def _build(self):
        # large scales can outgrow the window — keep the config scrollable
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(theme.sp(24), theme.sp(22), theme.sp(24), theme.sp(14))
        lay.setSpacing(theme.sp(14))

        t = QLabel("$ cat /etc/ytgrab.conf")
        t.setObjectName("h1")
        s = QLabel("applied immediately and persisted to the app profile")
        s.setObjectName("comment")
        lay.addWidget(t)
        lay.addWidget(s)
        lay.addSpacing(2)

        # -- dir: -------------------------------------------------------
        card = QFrame()
        card.setObjectName("card")
        c = QVBoxLayout(card)
        c.setContentsMargins(theme.sp(20), theme.sp(16), theme.sp(20), theme.sp(16))
        c.setSpacing(theme.sp(8))
        c.addWidget(self._conf("dir"))
        self.folder = QLineEdit(self.settings.download_dir)
        self.folder.setReadOnly(True)
        self.folder.setObjectName("folderInput")
        attach_line_menu(self.folder)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self.folder, 1)
        b = QPushButton("cd")
        b.setObjectName("ghostBtn")
        b.setFixedSize(theme.sp(44), theme.sp(30))
        b.clicked.connect(self.folder_open_requested.emit)
        b.setToolTip("change save folder")
        row.addWidget(b)
        c.addLayout(row)
        c.addWidget(self._note("# where videos and mp3s are written"))
        lay.addWidget(card)

        # -- fmt: -------------------------------------------------------
        card2 = QFrame()
        card2.setObjectName("card")
        c2 = QVBoxLayout(card2)
        c2.setContentsMargins(theme.sp(20), theme.sp(16), theme.sp(20), theme.sp(16))
        c2.setSpacing(theme.sp(8))
        c2.addWidget(self._conf("fmt"))
        self.pills = PillBar(
            [("720p", "720p"), ("1080p", "1080p"), ("mp3", "mp3")],
            default=self.settings.default_format,
        )
        c2.addWidget(self.pills)
        c2.addWidget(self._note(
            "# default at startup; the home page selector always wins"))
        lay.addWidget(card2)

        # -- jobs: --------------------------------------------------------
        card3 = QFrame()
        card3.setObjectName("card")
        c3 = QVBoxLayout(card3)
        c3.setContentsMargins(theme.sp(20), theme.sp(16), theme.sp(20), theme.sp(16))
        c3.setSpacing(theme.sp(8))
        c3.addWidget(self._conf("jobs"))
        row3 = QHBoxLayout()
        row3.setSpacing(6)
        self.spin = QSpinBox()
        self.spin.setRange(1, 8)
        self.spin.setValue(self.settings.max_concurrent)
        self.spin.setToolTip("parallel downloads (1-8)")
        self.spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.spin.setFixedWidth(theme.sp(56))
        self.spin.setFixedHeight(theme.sp(28))
        self.spin_down = QPushButton("−")
        self.spin_up = QPushButton("+")
        for b in (self.spin_down, self.spin_up):
            b.setObjectName("termBtn")
            b.setFixedSize(theme.sp(28), theme.sp(28))
            b.setCursor(Qt.PointingHandCursor)
        self.spin_down.clicked.connect(
            lambda: self.spin.setValue(max(1, self.spin.value() - 1)))
        self.spin_up.clicked.connect(
            lambda: self.spin.setValue(min(8, self.spin.value() + 1)))
        row3.addWidget(self.spin_down)
        row3.addWidget(self.spin)
        row3.addWidget(self.spin_up)
        row3.addStretch(1)
        c3.addLayout(row3)
        c3.addWidget(self._note("# more jobs at once = faster, more bandwidth"))
        lay.addWidget(card3)

        # -- phosphor: ----------------------------------------------------
        card4 = QFrame()
        card4.setObjectName("card")
        c4 = QVBoxLayout(card4)
        c4.setContentsMargins(theme.sp(20), theme.sp(16), theme.sp(20), theme.sp(16))
        c4.setSpacing(theme.sp(8))
        c4.addWidget(self._conf("phosphor"))
        self.theme_row = PillBar(
            [("green", "green"), ("amber", "amber")],
            default=self.settings.theme,
        )
        self.theme_row.changed.connect(self._theme_changed)
        c4.addWidget(self.theme_row)
        c4.addWidget(self._note("# p1 green crt or p3 amber crt"))
        lay.addWidget(card4)

        # -- scale: -------------------------------------------------------
        card5 = QFrame()
        card5.setObjectName("card")
        c5 = QVBoxLayout(card5)
        c5.setContentsMargins(theme.sp(20), theme.sp(16), theme.sp(20), theme.sp(16))
        c5.setSpacing(theme.sp(8))
        c5.addWidget(self._conf("scale"))
        self.scale_row = PillBar(
            [(str(v), f"{v}%") for v in UI_SCALES],
            default=str(self.settings.ui_scale),
        )
        self.scale_row.changed.connect(self._scale_changed)
        c5.addWidget(self.scale_row)
        c5.addWidget(self._note(
            "# interface size; takes effect after a restart"))
        lay.addWidget(card5)

        lay.addStretch(1)
        scroll.setWidget(body)
        outer.addWidget(scroll)

    # ------------------------------------------------------------------
    def _conf(self, key: str) -> QLabel:
        l = QLabel(f"{key}:")
        l.setObjectName("key")
        return l

    def _note(self, text: str) -> QLabel:
        l = QLabel(text)
        l.setObjectName("comment")
        l.setWordWrap(True)
        return l

    def _theme_changed(self, key: str):
        self.settings.theme = key
        self.save_requested.emit(self.settings)

    def _scale_changed(self, key: str):
        self.settings.ui_scale = int(key)
        self.save_requested.emit(self.settings)

    def set_folder(self, path: str):
        self.folder.setText(path)

    def current(self) -> Settings:
        s = self.settings
        s.download_dir = self.folder.text()
        s.default_format = self.pills.value()
        s.max_concurrent = self.spin.value()
        s.ui_scale = int(self.scale_row.value()) if hasattr(self, "scale_row") else s.ui_scale
        return s
