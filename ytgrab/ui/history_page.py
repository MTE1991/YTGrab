"""History page: table of past downloads with search, reopen, retry."""
from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .. import models
from ..queue_manager import QueueManager
from . import theme
from .cells import open_path, short, status_chip, style_table
from .widgets import attach_line_menu


class HistoryPage(QWidget):
    def __init__(self, queue: QueueManager, parent=None):
        super().__init__(parent)
        self.queue = queue
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(theme.sp(24), theme.sp(22), theme.sp(24), theme.sp(14))
        lay.setSpacing(theme.sp(14))

        head = QHBoxLayout()
        head.setSpacing(theme.sp(8))
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        t = QLabel("$ history")
        t.setObjectName("h1")
        s = QLabel("every finished job, newest first — grep to filter")
        s.setObjectName("comment")
        title_box.addWidget(t)
        title_box.addWidget(s)
        head.addLayout(title_box)
        head.addStretch(1)
        self.search = QLineEdit()
        self.search.setPlaceholderText("grep <pattern>…")
        attach_line_menu(self.search)
        self.search.setFixedHeight(theme.sp(32))
        self.search.setMinimumWidth(theme.sp(220))
        self.search.textChanged.connect(self.refresh)
        self.btn_open = QPushButton("dir")
        self.btn_open.setObjectName("ghostBtn")
        self.btn_open.setFixedHeight(theme.sp(32))
        self.btn_open.clicked.connect(self._open_selected)
        self.btn_open.setToolTip("open containing folder")
        self.btn_clear = QPushButton("rm all")
        self.btn_clear.setObjectName("ghostBtn")
        self.btn_clear.setFixedHeight(theme.sp(32))
        self.btn_clear.clicked.connect(self._clear)
        self.btn_clear.setToolTip("wipe history file")
        head.addWidget(self.search)
        head.addWidget(self.btn_open)
        head.addWidget(self.btn_clear)
        lay.addLayout(head)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["title", "fmt", "status", "duration", "when", "saved as"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        style_table(self.table)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(5, QHeaderView.Stretch)
        self.table.itemDoubleClicked.connect(self._reopen)
        lay.addWidget(self.table, 1)

        self.summary = QLabel("")
        self.summary.setObjectName("comment")
        lay.addWidget(self.summary)

    # ------------------------------------------------------------------
    def refresh(self):
        needle = self.search.text().strip().lower()
        entries = self.queue.history_entries()
        rows = [
            e for e in entries
            if not needle or needle in (e.title or "").lower()
            or needle in (e.url or "").lower()
        ]
        t = self.table
        t.setRowCount(0)
        for e in rows:
            r = t.rowCount()
            t.insertRow(r)
            t.setItem(r, 0, QTableWidgetItem(e.title or e.url))
            t.setItem(r, 1, QTableWidgetItem(e.fmt.value))
            t.setItem(r, 2, QTableWidgetItem(status_chip(e.status)[0]))
            t.setItem(r, 3, QTableWidgetItem(models.human_duration(e.duration)))
            import time as _t
            if e.finished_at:
                when = _t.strftime("%Y-%m-%d %H:%M", _t.localtime(e.finished_at))
            else:
                when = "—"
            t.setItem(r, 4, QTableWidgetItem(when))
            t.setItem(r, 5, QTableWidgetItem(short(e.final_path, 46)))
        done = sum(1 for e in entries if e.status is models.Status.COMPLETED)
        self.summary.setText(
            f"{len(rows)} shown · {len(entries)} total · {done} completed"
        )

    def _reopen(self, item):
        row = item.row()
        entries = self.queue.history_entries()
        needle = self.search.text().strip().lower()
        rows = [
            e for e in entries
            if not needle or needle in (e.title or "").lower()
            or needle in (e.url or "").lower()
        ]
        if 0 <= row < len(rows):
            open_path(rows[row].final_path or rows[row].folder)

    def _open_selected(self):
        sel = self.table.selectedItems()
        if not sel:
            return
        self._reopen(sel[0])

    def _clear(self):
        self.queue.clear_history()
        self.refresh()
