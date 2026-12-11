"""Application icon, generated with QPainter — a terminal prompt mark.

The v1.0 rounded brand square became a square black terminal with a
phosphor ``>`` prompt and a block cursor — the app mark for the retro
Unix look.  ``build_qicon(theme)`` recolors it when the phosphor changes.
"""
from __future__ import annotations

from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import (
    QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap,
)


def _mono_font(size: int, bold: bool = False) -> QFont:
    fam = QFontDatabase.systemFont(QFontDatabase.FixedFont).family()
    f = QFont(fam)
    f.setPointSize(size)
    f.setBold(bold)
    f.setStyleHint(QFont.Monospace)
    return f


def paint_mark(p: QPainter, color: str) -> None:
    """Draw the mark into an open painter (body 0..256)."""
    # black terminal body with phosphor frame — square, no rounding
    p.setPen(QColor(color))
    p.setBrush(QColor("#000000"))
    p.drawRect(QRectF(8, 8, 240, 240))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(12, 12, 232, 232))

    # prompt glyph + block cursor
    p.setPen(QColor(color))
    p.setFont(_mono_font(80, bold=True))
    p.drawText(QRectF(0, 10, 190, 150), Qt.AlignCenter, ">")
    p.fillRect(QRectF(150, 148, 26, 44), QColor(color))


def build_icon(color: str = "#5cffa0") -> QPixmap:
    """The app mark as a 256px pixmap (labels, about page)."""
    pm = QPixmap(256, 256)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, False)   # crisp terminal look
    paint_mark(p, color)
    p.end()
    return pm


def build_qicon(color: str = "#5cffa0") -> QIcon:
    """The app mark as a QIcon (window/taskbar icon)."""
    return QIcon(build_icon(color))
