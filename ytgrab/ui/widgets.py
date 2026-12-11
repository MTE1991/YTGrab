"""Reusable custom widgets: pills, chips, terminal toast.

Retro style: chips are flat bracketed text tags (``[ OK ]``), the toast is
a transient log line pinned top-right, and the pill bar keeps its inverse
video selection.
"""
from __future__ import annotations

from PyQt5.QtCore import QEvent, QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QGuiApplication, QPainter
from PyQt5.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton,
    QWidget,
)

from . import theme
from .anim import fade_in


class PillBar(QWidget):
    """Row of exclusive checkable pills (fmt: 720p/1080p/mp3 selector)."""

    def __init__(self, options: list[tuple[str, str]], default: str, parent=None):
        super().__init__(parent)
        self._buttons: dict[str, QPushButton] = {}
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(theme.sp(6))
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        for key, label in options:
            b = QPushButton(label)
            b.setObjectName("pill")
            b.setCheckable(True)
            b.setFixedHeight(theme.sp(30))
            b.setMinimumWidth(theme.sp(76))
            b.setCursor(Qt.PointingHandCursor)
            b.setProperty("pillKey", key)
            b.clicked.connect(lambda *_, k=key: self._pick(k))
            self._group.addButton(b)
            self._buttons[key] = b
            lay.addWidget(b)
        lay.addStretch(1)
        self._value = default
        if default in self._buttons:
            self._buttons[default].setChecked(True)

    def _pick(self, key: str) -> None:
        if self._value != key:
            self._value = key
            self.changed.emit(self._value)

    changed = pyqtSignal(str)

    def value(self) -> str:
        return self._value

    def set_value(self, key: str) -> None:
        if key in self._buttons and key != self._value:
            self._value = key
            for k, b in self._buttons.items():
                b.setChecked(k == key)
            self.changed.emit(key)


def line_menu(le: QLineEdit, paste_text: str | None = None) -> QMenu:
    """Qt-drawn edit menu for a line edit.

    The platform theme can hand out a native menu that swallows the click,
    so right-click cut/copy/paste did nothing.  This menu is drawn by Qt in
    the terminal style and calls the line edit's own slots.

    ``paste_text`` is captured before the menu opens: on Wayland a popup
    surface cannot read the system clipboard, so ``QLineEdit.paste()``
    would insert nothing from another app.
    """
    m = QMenu(le)
    ro = le.isReadOnly()
    has_sel = le.hasSelectedText()
    if paste_text is None:
        paste_text = QGuiApplication.clipboard().text()

    def add(label: str, hint: str, slot, enabled: bool) -> None:
        a = m.addAction(f"{label}\t{hint}" if hint else label)
        a.setEnabled(bool(enabled))
        a.triggered.connect(slot)

    add("undo", "ctrl+z", le.undo, le.isUndoAvailable() and not ro)
    add("redo", "ctrl+shift+z", le.redo, le.isRedoAvailable() and not ro)
    m.addSeparator()
    add("cut", "ctrl+x", le.cut, has_sel and not ro)
    add("copy", "ctrl+c", le.copy, has_sel)
    add("paste", "ctrl+v", lambda: le.insert(paste_text),
        bool(paste_text) and not ro)
    add("delete", "del", le.del_, has_sel and not ro)
    m.addSeparator()
    add("select all", "ctrl+a", le.selectAll, bool(le.text()))
    return m


def attach_line_menu(le: QLineEdit) -> None:
    """Use :func:`line_menu` for a line edit's right-click menu."""
    le.setContextMenuPolicy(Qt.CustomContextMenu)

    def show(pos, w=le):
        # read the clipboard while the window still has focus
        text = QGuiApplication.clipboard().text()
        line_menu(w, text).exec_(w.mapToGlobal(pos))

    le.customContextMenuRequested.connect(show)


class Chip(QLabel):
    """Flat text tag, no box: ``queued`` / ``done`` / ``fail`` …"""

    KIND_TO_NAME = {
        "plain": "chip", "ok": "chipOk", "err": "chipErr",
        "warn": "chipWarn", "720p": "chipBright", "1080p": "chipBright",
        "mp3": "chipBright", "bright": "chipBright",
    }

    def __init__(self, text: str = "", kind: str = "plain", parent=None):
        super().__init__(text, parent)
        self._kind = kind
        self.apply_kind(kind)

    def apply_kind(self, kind: str) -> None:
        self._kind = kind
        self.setObjectName(self.KIND_TO_NAME.get(kind, "chip"))
        # re-polish so QSS keyed on the new objectName takes effect
        self.style().unpolish(self)
        self.style().polish(self)

    def set_text(self, text: str) -> None:
        if text != self.text():
            self.setText(text)

    def kind(self) -> str:
        return self._kind

    def update_pair(self, text: str, kind: str) -> None:
        """Refresh in place; no-op when nothing visible changed.

        Called on every progress tick — guards against the flicker a
        polish/repaint cycle per tick would otherwise cause.
        """
        if text == self.text() and kind == self._kind:
            return
        if text != self.text():
            self.setText(text)
        self.apply_kind(kind)


class Toast(QWidget):
    """Transient log-style banner (bottom-right, auto-dismiss).

    Renders as ``[ OK ] message text`` — the tag is colored by kind.  It
    sits above the status bar so it never covers the page header or table.
    """

    TAGS = {"ok": "[ OK ]", "err": "[FAIL]", "warn": "[WARN]",
            "info": "[INFO]"}
    MARGIN = 20
    BOTTOM_GAP = 48          # status bar + breathing room

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("toastTerm")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        bar = QFrame()
        bar.setObjectName("toastBar")
        bar.setFixedWidth(theme.sp(3))
        lay.addWidget(bar)
        body = QHBoxLayout()
        body.setContentsMargins(theme.sp(12), theme.sp(8), theme.sp(14), theme.sp(8))
        body.setSpacing(theme.sp(8))
        self._tag = QLabel("[INFO]")
        self._tag.setObjectName("toastTag")
        self._msg = QLabel()
        self._msg.setObjectName("toastMsg")
        body.addWidget(self._tag)
        body.addWidget(self._msg)
        lay.addLayout(body)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self._kind = "info"
        self.hide()
        # alpha background: the page must show through the toast
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        parent.installEventFilter(self)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 150))
        p.setPen(QColor(theme.current()["border"]))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))

    def eventFilter(self, obj, ev):
        if obj is self.parentWidget() and ev.type() == QEvent.Resize and self.isVisible():
            self._place()
        return super().eventFilter(obj, ev)

    def _place(self) -> None:
        p = self.parentWidget()
        if p is None:
            return
        # the layout must settle before we read our own size, otherwise the
        # toast is placed with a stale width and clips at the window edge
        self.ensurePolished()
        if self.layout() is not None:
            self.layout().activate()
        self.adjustSize()
        w = self.width()
        m = theme.sp(self.MARGIN)
        x = max(m, p.width() - w - m)
        y = max(theme.sp(40), p.height() - self.height() - theme.sp(self.BOTTOM_GAP))
        self.move(x, y)

    def show_message(self, text: str, kind: str = "info", msec: int = 3200) -> None:
        self._tag.setText(self.TAGS.get(kind, "[INFO]"))
        self._tag.setProperty("kind", kind)
        self._tag.style().unpolish(self._tag)
        self._tag.style().polish(self._tag)
        self._msg.setText(text)
        self._kind = kind
        self._place()
        self.show()
        self.raise_()
        # labels settle one event-loop turn later — re-place then, so the
        # toast width always matches the text it draws
        QTimer.singleShot(0, self._place)
        fade_in(self, 140)
        self._timer.start(msec)
