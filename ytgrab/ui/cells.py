"""Per-row cell widgets for the queue table + terminal status helpers.

v1.1 retro-terminal restyle: the glossy progress bar became an ASCII bar
``[████████░░░░░░░░] 47%``, chips are bracketed text tags, and row actions
are shell-style commands (``[x]`` cancel, ``[r]`` retry, ``dir``, ``rm``).
"""
from __future__ import annotations

import os
import subprocess
import sys

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget, QWidget,
)

from .. import models
from . import theme


def style_table(t: QTableWidget) -> None:
    """Shared table metrics: tall rows, thin header, a touch of tracking."""
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(theme.sp(34))
    t.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
    h = t.horizontalHeader()
    h.setFixedHeight(theme.sp(34))
    f = QFont(h.font())
    f.setLetterSpacing(QFont.AbsoluteSpacing, 0.6)
    h.setFont(f)


# ---------------------------------------------------------------------------
# status / format → chip (text, kind)
# ---------------------------------------------------------------------------

_STATUS_CHIP = {
    models.Status.QUEUED: ("queued", "plain"),
    models.Status.RESOLVING: ("resolving", "warn"),
    models.Status.DOWNLOADING: ("xfer", "bright"),
    models.Status.PROCESSING: ("postproc", "warn"),
    models.Status.COMPLETED: ("done", "ok"),
    models.Status.ERROR: ("fail", "err"),
    models.Status.CANCELLED: ("cancel", "plain"),
}


def status_chip(status: models.Status) -> tuple[str, str]:
    return _STATUS_CHIP.get(status, (status.value, "plain"))


def fmt_chip(fmt: models.Format) -> tuple[str, str]:
    return (fmt.value.upper() if fmt.value != "mp3" else "MP3", fmt.value)


def short(text: str, n: int) -> str:
    text = text or ""
    return text if len(text) <= n else text[: n - 1] + "…"


# ---------------------------------------------------------------------------
# ASCII progress bar
# ---------------------------------------------------------------------------

BAR_WIDTH = 16
_FULL, _EMPTY = "█", "░"


def ascii_bar(pct: float, width: int = BAR_WIDTH) -> str:
    """Render a percent as an ASCII bar; negative → indeterminate dashes."""
    if pct is None or pct < 0:
        return "-" * width
    filled = round(pct / 100.0 * width)
    filled = max(0, min(width, filled))
    return _FULL * filled + _EMPTY * (width - filled)


class ProgressCell(QWidget):
    """``[████████░░░░░░░░] 47%`` — filled part bright, tail dimmed.

    Two labels sit side by side with zero spacing so the bar looks like one
    string: ``bar`` holds ``[████████`` (bright) and ``barDim`` holds the
    remaining ``░░░░░░░░]`` in the faint phosphor.  ``bar`` keeps the full
    filled prefix semantics the tests rely on.
    """

    def __init__(self, item: models.DownloadItem, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(theme.sp(10), theme.sp(4), theme.sp(10), theme.sp(4))
        lay.setSpacing(0)
        self.bar = QLabel()
        self.bar.setObjectName("bar")
        self.bar_dim = QLabel()
        self.bar_dim.setObjectName("barDim")
        self.pct = QLabel("")
        self.pct.setObjectName("comment")
        self.pct.setFixedWidth(theme.sp(46))
        self.pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lay.addWidget(self.bar)
        lay.addWidget(self.bar_dim)
        lay.addSpacing(theme.sp(8))
        lay.addWidget(self.pct)
        lay.addStretch(1)
        self.apply(item)

    def apply(self, item: models.DownloadItem) -> None:
        # compute the target state first — a no-op tick must not touch
        # any label, otherwise the repaint per progress hook flickers
        if item.status is models.Status.PROCESSING:
            fill, tail, pct = "", "— loading —", ""
        elif item.status is models.Status.COMPLETED:
            fill, tail, pct = "[" + _FULL * BAR_WIDTH + "]", "", "100%"
        elif item.status is models.Status.DOWNLOADING and item.progress >= 0:
            n = max(0, min(BAR_WIDTH, round(item.progress / 100.0 * BAR_WIDTH)))
            fill = "[" + _FULL * n
            tail = _EMPTY * (BAR_WIDTH - n) + "]"
            pct = f"{item.progress:.0f}%"
        else:
            fill, tail, pct = "", "[" + _EMPTY * BAR_WIDTH + "]", "…"

        if (self.bar.text() == fill and self.bar_dim.text() == tail
                and self.pct.text() == pct):
            return   # nothing visible changed — no repaint, no flicker

        self.bar.setText(fill)
        self.bar_dim.setText(tail)
        self.pct.setText(pct)


def ensure_progress(t, row, item) -> ProgressCell:
    """Return the row's live ProgressCell, installing one if missing.

    The in-place row refresh calls this instead of constructing a new
    cell per tick — the bar/pct labels are then updated by .apply().
    """
    w = t.cellWidget(row, 3)
    if isinstance(w, ProgressCell):
        return w
    w = ProgressCell(item)
    t.setCellWidget(row, 3, w)
    return w


# ---------------------------------------------------------------------------
# row actions — shell commands
# ---------------------------------------------------------------------------

class RowActions(QWidget):
    """Per-row buttons rendered as terminal commands.

    Busy/pending rows get ``[x]``; finished rows get retry/dir/rm.  The
    emitted action string is stable: cancel | retry | open | remove.
    """

    action_requested = pyqtSignal(str, str)   # action, item_id

    def __init__(self, item: models.DownloadItem, parent=None):
        super().__init__(parent)
        self.item_id = item.id
        self.setMinimumWidth(theme.sp(96))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(theme.sp(8), 0, theme.sp(4), 0)
        lay.setSpacing(theme.sp(2))

        busy = item.status.is_busy
        pending = item.status.is_pending
        done = item.status is models.Status.COMPLETED
        failed = item.status is models.Status.ERROR
        cancelled = item.status is models.Status.CANCELLED

        def add(label: str, tip: str, action: str) -> None:
            b = QPushButton(label)
            b.setToolTip(tip)
            b.setObjectName("termBtn")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda *_, a=action: self.action_requested.emit(a, self.item_id))
            lay.addWidget(b)

        if busy or pending:
            add("[x]", "cancel", "cancel")
        else:
            if failed or cancelled or done:
                add("[r]", "retry", "retry")
            if done and item.final_path:
                add("dir", "open folder", "open")
            add("rm", "remove", "remove")
        lay.addStretch(1)
        # mode flag: True = [x] cell, False = terminal cell ([r]/dir/rm)
        self.cancel_mode = busy or pending


def ensure_actions(t, row, item) -> RowActions:
    """Keep the actions cell in step with the item's state.

    Swaps the widget at most once per busy↔terminal transition, so the
    per-tick in-place row update never churns the cell (flicker guard).
    """
    w = t.cellWidget(row, 6)
    want_cancel = item.status.is_busy or item.status.is_pending
    if isinstance(w, RowActions) and w.cancel_mode == want_cancel:
        return w
    w = RowActions(item)
    t.setCellWidget(row, 6, w)
    return w


# ---------------------------------------------------------------------------
# OS folder opener
# ---------------------------------------------------------------------------

def open_path(path: str) -> None:
    path = str(path)
    try:
        if sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except OSError:
        pass  # best-effort; headless test boxes simply ignore it
