"""Main window: sidebar navigation + stacked pages, toast, status bar."""
from __future__ import annotations

import os
from pathlib import Path

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QGuiApplication
from PyQt5.QtWidgets import (
    QAbstractItemView, QApplication, QFileDialog, QFrame, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
    QPushButton, QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

from .. import config, models
from .. import playlist as playlist_mod
from ..config import Settings
from ..queue_manager import QueueManager
from . import theme
from .cells import (
    ProgressCell, RowActions, ensure_actions, ensure_progress,
    fmt_chip, open_path, short, status_chip, style_table,
)
from .history_page import HistoryPage
from .settings_page import SettingsPage
from .about_page import AboutPage
from .icon import build_qicon
from .probe import ProbeThread
from .sidebar import Sidebar
from .widgets import attach_line_menu
from .theme import PALETTES
from .widgets import Chip, PillBar, Toast

APP_NAME = "YTGrab"
VERSION = "1.0.0"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def item_url_label(url: str) -> str:
    url = (url or "").strip()
    if "list=" in url:
        return "Playlist " + url.split("list=")[-1].split("&")[0]
    if "v=" in url:
        return url.split("v=")[-1].split("&")[0]
    return url[:60]


def right_item(text: str) -> QTableWidgetItem:
    it = QTableWidgetItem(text)
    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
    return it


def divider() -> QFrame:
    """A 1px hairline rule between content blocks."""
    line = QFrame()
    line.setObjectName("rule")
    line.setFixedHeight(1)
    return line


class HomePage(QWidget):
    """Input card + live queue table."""

    add_requested = pyqtSignal(str, str, str)          # url, fmt, folder
    playlist_expand_requested = pyqtSignal(str, str, str)
    browse_requested = pyqtSignal()
    clear_done_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(theme.sp(24), theme.sp(22), theme.sp(24), theme.sp(14))
        outer.setSpacing(theme.sp(14))

        outer.addWidget(self._input_card())
        outer.addWidget(self._queue_card(), 1)

    # -- input card: a shell session -----------------------------------
    def _input_card(self):
        card = QFrame()
        card.setObjectName("card")
        box = QVBoxLayout(card)
        box.setContentsMargins(theme.sp(20), theme.sp(16), theme.sp(20), theme.sp(14))
        box.setSpacing(theme.sp(12))

        # $ ytgrab <url…>
        row1 = QHBoxLayout()
        row1.setSpacing(theme.sp(8))
        prompt = QLabel("$")
        prompt.setObjectName("bright")
        cmd = QLabel("ytgrab")
        cmd.setObjectName("dim")
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("<youtube video or playlist url>")
        attach_line_menu(self.url_input)
        self.url_input.setMinimumHeight(theme.sp(32))
        self.btn_add = QPushButton("exec")
        self.btn_add.setObjectName("primaryBtn")
        self.btn_add.setFixedHeight(theme.sp(32))
        self.btn_add.setMinimumWidth(theme.sp(64))
        self.btn_add.clicked.connect(self._on_add_clicked)
        self.btn_add.setToolTip("Add to queue (Enter)")
        row1.addWidget(prompt)
        row1.addWidget(cmd)
        row1.addWidget(self.url_input, 1)
        row1.addWidget(self.btn_add)
        box.addLayout(row1)
        box.addWidget(divider())

        # fmt: …  dir: …
        row2 = QHBoxLayout()
        row2.setSpacing(theme.sp(10))
        fmt_label = QLabel("fmt:")
        fmt_label.setObjectName("comment")
        dir_label = QLabel("dir:")
        dir_label.setObjectName("comment")
        self.pills = PillBar(
            [("720p", "720p"), ("1080p", "1080p"), ("mp3", "mp3")],
            default="1080p",
        )
        self.folder_input = QLineEdit()
        self.folder_input.setObjectName("folderInput")
        self.folder_input.setReadOnly(True)
        self.folder_input.setPlaceholderText("/downloads")
        attach_line_menu(self.folder_input)
        self.btn_folder = QPushButton("cd")
        self.btn_folder.setObjectName("ghostBtn")
        self.btn_folder.setFixedSize(theme.sp(44), theme.sp(30))
        self.btn_folder.clicked.connect(self.browse_requested.emit)
        self.btn_folder.setToolTip("change save folder")
        row2.addWidget(fmt_label)
        row2.addWidget(self.pills)
        row2.addSpacing(theme.sp(14))
        row2.addWidget(dir_label)
        row2.addWidget(self.folder_input, 1)
        row2.addWidget(self.btn_folder)
        box.addLayout(row2)

        # comment line
        self.hint = QLabel(
            "# paste with ctrl+v · enter queues the link · playlist urls expand automatically · mp3 needs ffmpeg"
        )
        self.hint.setObjectName("comment")
        self.hint.setWordWrap(True)
        box.addWidget(self.hint)
        return card

    # -- queue card: ps-style table -------------------------------------
    def _queue_card(self):
        card = QFrame()
        card.setObjectName("card")
        box = QVBoxLayout(card)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)

        header = QHBoxLayout()
        header.setContentsMargins(theme.sp(20), theme.sp(14), theme.sp(20), theme.sp(10))
        header.setSpacing(0)
        title = QLabel("$ jobs")
        title.setObjectName("h2")
        header.addWidget(title)
        header.addStretch(1)

        self.chip_active = Chip("0 run", "plain")
        self.chip_active.setToolTip("currently transferring")
        self.chip_done = Chip("0 done", "ok")
        self.chip_err = Chip("0 fail", "err")
        self.btn_clear_done = QPushButton("clear")
        self.btn_clear_done.setObjectName("ghostBtn")
        self.btn_clear_done.setFixedHeight(theme.sp(28))
        self.btn_clear_done.clicked.connect(self.clear_done_requested.emit)
        self.btn_clear_done.setToolTip("remove finished rows")
        header.addWidget(self.chip_active)
        header.addSpacing(theme.sp(14))
        header.addWidget(self.chip_done)
        header.addSpacing(theme.sp(14))
        header.addWidget(self.chip_err)
        header.addSpacing(theme.sp(20))
        header.addWidget(self.btn_clear_done)
        box.addLayout(header)

        cols = ["title", "fmt", "status", "progress", "speed", "eta", ""]
        t = QTableWidget(0, len(cols))
        t.setHorizontalHeaderLabels(cols)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setShowGrid(False)
        t.setFocusPolicy(Qt.NoFocus)
        t.setAlternatingRowColors(True)
        t.setWordWrap(False)
        style_table(t)
        h = t.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        h.setSectionResizeMode(1, QHeaderView.Fixed)
        h.resizeSection(1, theme.sp(86))
        h.setSectionResizeMode(2, QHeaderView.Fixed)
        h.resizeSection(2, theme.sp(106))
        h.setSectionResizeMode(3, QHeaderView.Fixed)
        h.resizeSection(3, theme.sp(216))
        h.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(6, QHeaderView.Fixed)
        h.resizeSection(6, theme.sp(112))
        self.table = t
        box.addWidget(t, 1)

        self.empty = QLabel("# queue empty — paste a link above")
        self.empty.setObjectName("empty")
        self.empty.setAlignment(Qt.AlignCenter)
        box.addWidget(self.empty, 1)
        return card

    # -- events ------------------------------------------------------------
    def _on_add_clicked(self) -> None:
        url = self.url_input.text().strip()
        if not url:
            self.set_hint("Please paste a YouTube link first.")
            self.url_input.setFocus()
            return
        if not playlist_mod.looks_like_youtube(url):
            self.set_hint("That doesn't look like a YouTube link (youtube.com or youtu.be).")
            return
        folder = self.folder_input.text().strip() or os.path.expanduser("~/Downloads")
        fmt = self.pills.value()
        if playlist_mod.is_playlist_url(url) and "watch?" not in url:
            self.playlist_expand_requested.emit(url, fmt, folder)
        else:
            self.add_requested.emit(url, fmt, folder)

    def set_folder(self, path: str) -> None:
        self.folder_input.setText(path)

    def set_hint(self, text: str) -> None:
        self.hint.setText(text)

    def url_text(self) -> str:
        return self.url_input.text().strip()

    def clear_url(self) -> None:
        self.url_input.clear()


# ---------------------------------------------------------------------------
# main window
# ---------------------------------------------------------------------------

class MainWindow(QMainWindow):
    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = config.ensure_defaults(settings)
        self._applied_scale = self.settings.ui_scale
        self.queue = QueueManager(self.settings)
        self._probe_thread = None

        # flicker guard plumbing: coalesced repaint for busy rows
        self._dirty_rows: dict = {}
        self._paint_timer = QTimer(self)
        self._paint_timer.setSingleShot(True)
        self._paint_timer.timeout.connect(self._flush_dirty_rows)

        theme.apply(QApplication.instance(), self.settings.theme, self._applied_scale)
        self._palette = PALETTES.get(self.settings.theme, PALETTES["green"])

        self.setWindowTitle(f"{APP_NAME} — youtube downloader [tty0]")
        self.setWindowIcon(build_qicon(self._palette["phosphor"]))
        # grow with the UI scale, but never past the usable screen
        w, h = theme.sp(1080), theme.sp(720)
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            w = min(w, max(theme.sp(980), avail.width() - theme.sp(40)))
            h = min(h, max(theme.sp(560), avail.height() - theme.sp(40)))
        self.resize(w, h)
        self.setMinimumSize(theme.sp(980), theme.sp(560))

        root = QHBoxLayout()
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.sidebar = Sidebar(self._nav, self._toggle_theme)
        root.addWidget(self.sidebar)

        self.pages = QStackedWidget()
        self.home = HomePage()
        self.page_history = HistoryPage(self.queue)
        self.page_settings = SettingsPage(self.settings)
        self.page_about = AboutPage()
        self.pages.addWidget(self.home)          # 0
        self.pages.addWidget(self.page_history)  # 1
        self.pages.addWidget(self.page_settings) # 2
        self.pages.addWidget(self.page_about)    # 3
        root.addWidget(self.pages, 1)

        wrap = QWidget()
        wrap.setLayout(root)
        self.setCentralWidget(wrap)

        self.toast = Toast(self)
        self.statusBar().showMessage("login: ytgrab session ready")
        self._meta = QLabel()
        self._meta.setObjectName("comment")
        self.statusBar().addPermanentWidget(self._meta)
        self.sidebar.set_theme_label(self.settings.theme)
        self._refresh_meta()

        self._wire()
        self._apply_initial_state()
        self._nav("home")

    # ------------------------------------------------------------------
    def _nav(self, key: str) -> None:
        idx = {"home": 0, "history": 1, "settings": 2, "about": 3}[key]
        self.pages.setCurrentIndex(idx)
        self.sidebar.set_active(key)
        if key == "history":
            self.page_history.refresh()
        if key == "settings":
            self.page_settings.set_folder(self.settings.download_dir)

    def _toggle_theme(self) -> None:
        """Cycle the phosphor: green ↔ amber."""
        new = "amber" if self.settings.theme == "green" else "green"
        self.settings.theme = new
        self._palette = theme.apply(QApplication.instance(), new, self._applied_scale)
        config.save(self.settings)
        self.setWindowIcon(build_qicon(self._palette["phosphor"]))
        self.sidebar.set_theme_label(new)
        self.page_settings.theme_row.set_value(new)
        self._refresh_meta()
        self.toast.show_message(f"phosphor: {new}", "info", 1500)

    # ------------------------------------------------------------------
    def _wire(self):
        q = self.queue
        q.item_updated.connect(self._on_item_updated)
        q.item_finished.connect(self._on_item_finished)
        q.item_failed.connect(self._on_item_failed)
        q.item_cancelled.connect(self._on_item_cancelled)
        q.active_changed.connect(self._update_chips)

        home = self.home
        home.add_requested.connect(self._add_download)
        home.playlist_expand_requested.connect(self._expand_playlist)
        home.browse_requested.connect(self._pick_folder)
        home.clear_done_requested.connect(self._clear_finished)
        home.url_input.returnPressed.connect(home._on_add_clicked)

        # right-click row menu
        home.table.setContextMenuPolicy(Qt.CustomContextMenu)
        home.table.customContextMenuRequested.connect(self._show_row_menu)

        self.page_settings.save_requested.connect(self._save_settings)
        self.page_settings.folder_open_requested.connect(self._pick_folder)

        # safety pump: keeps the queue moving even if a signal is missed
        self._tick = QTimer(self)
        self._tick.timeout.connect(self.queue.pump)
        self._tick.start(1500)

    def _apply_initial_state(self):
        self.home.set_folder(self.settings.download_dir)
        self.home.pills.set_value(self.settings.default_format)
        self._rebuild_table()
        self._update_chips()
        self.queue.pump()

    # ------------------------------------------------------------------
    # adding downloads
    # ------------------------------------------------------------------
    def _add_download(self, url: str, fmt: str, folder: str):
        folder = folder or self.settings.download_dir
        self.queue.enqueue(url, models.Format(fmt), folder)
        self.queue.pump()
        self.home.clear_url()
        self.home.set_hint(
            f"# queued: {self.queue.stats['queued']} · running: "
            f"{self.queue.stats['active']} — keep pasting urls while they xfer"
        )
        self._rebuild_table()

    def _expand_playlist(self, url: str, fmt: str, folder: str):
        self.home.set_hint("# reading playlist…")
        self._probe_thread = ProbeThread(url)
        self._probe_thread.done.connect(
            lambda entries, kind:
                self._on_playlist_expanded(entries, kind, fmt, folder)
        )
        self._probe_thread.failed.connect(self._on_probe_failed)
        self._probe_thread.start()

    def _on_playlist_expanded(self, entries, kind, fmt, folder, url=None):
        if kind != "playlist" or not entries:
            # flat probe found nothing usable → treat as single link
            self._add_download(url or self.home.url_text(), fmt, folder)
            return
        for e in entries:
            self.queue.enqueue(e["url"], models.Format(fmt), folder)
        self.queue.pump()
        self.home.clear_url()
        self.home.set_hint(f"# queued {len(entries)} videos from playlist")
        self.toast.show_message(f"queued {len(entries)} videos", "ok")
        self._rebuild_table()

    def _on_probe_failed(self, msg: str):
        self.home.set_hint(f"# cannot read link: {msg}")
        self.toast.show_message("cannot read that link", "err", 4000)

    # ------------------------------------------------------------------
    def _pick_folder(self):
        start = self.settings.download_dir or os.path.expanduser("~/Downloads")
        d = QFileDialog.getExistingDirectory(self, "choose download folder", start)
        if not d:
            return
        self.settings.download_dir = d
        config.save(self.settings)
        self.home.set_folder(d)
        self.page_settings.set_folder(d)
        self._refresh_meta()
        self.statusBar().showMessage(f"dir: {d}")

    # ------------------------------------------------------------------
    # table rendering
    # ------------------------------------------------------------------
    def _on_item_updated(self, item):
        if item.status.is_busy or item.status.is_pending:
            self._update_row(item)
        else:
            # terminal transitions rebuild the whole table
            self._rebuild_table()

    # -- busy-row fast path ------------------------------------------------
    # yt-dlp progress hooks fire several times a second per active row.
    # Rebuilding cell widgets at that rate caused the visible flicker:
    # every tick destroyed five widgets (2 chips + bar + actions), then
    # repainted the fresh ones.  Instead the row is updated in place —
    # the widgets are kept and only their text is refreshed — and the
    # repaint is coalesced to at most one per PAINT_MS anyway.
    def _update_row(self, item):
        row = self._row_for_id(item.id)
        if row < 0:
            self._rebuild_table()
            return
        self._dirty_rows[item.id] = item
        self._schedule_paint()

    def _row_for_id(self, item_id: str) -> int:
        t = self.home.table
        for r in range(t.rowCount()):
            w = t.cellWidget(r, 6)
            if w and getattr(w, "item_id", "") == item_id:
                return r
        return -1

    def _fill_row(self, t, row, item):
        """Create the widgets for one row.  Called by _rebuild_table
        (fresh table) and by the row refresh below; either way the row's
        widgets are only constructed here, never on a progress tick.
        """
        t.setItem(row, 0, QTableWidgetItem(item.title or item_url_label(item.url)))
        t.setCellWidget(row, 1, chip_widget(fmt_chip(item.fmt)))
        t.setCellWidget(row, 2, chip_widget(status_chip(item.status)))
        ensure_progress(t, row, item)
        t.setItem(row, 4, right_item(item.speed or "—"))
        eta = item.eta if item.eta >= 0 else -1
        t.setItem(row, 5, right_item(models.human_eta(eta)))
        w = RowActions(item)
        w.action_requested.connect(self._row_action)
        t.setCellWidget(row, 6, w)

    def _rebuild_table(self):
        t = self.home.table
        t.setRowCount(0)
        for item in self.queue.items:
            row = t.rowCount()
            t.insertRow(row)
            self._fill_row(t, row, item)
        has_rows = t.rowCount() > 0
        t.setVisible(has_rows)
        self.home.empty.setVisible(not has_rows)
        self._update_chips()

    # -- repaint plumbing ---------------------------------------------------
    # One QTimer for all dirty rows: repeated calls within PAINT_MS
    # collapse into a single flush, so the queue table never repaints
    # faster than the eye can follow.
    PAINT_MS = 100

    def _schedule_paint(self):
        if self._paint_timer.isActive():
            return
        self._paint_timer.start(self.PAINT_MS)

    def _flush_dirty_rows(self):
        self._paint_timer.stop()
        t = self.home.table
        by_id = {i.id: i for i in self.queue.items}
        for item_id, item in self._dirty_rows.items():
            row = self._row_for_id(item_id)
            if row < 0 or item_id not in by_id:
                continue   # stale — a full rebuild is on its way
            self._refresh_row_contents(t, row, by_id[item_id])
        self._dirty_rows.clear()
        self._update_chips()

    def _refresh_row_contents(self, t, row, item):
        """Update one row's widgets in place — no widget is created or
        destroyed here, which is what eliminates the flicker.
        """
        it0 = t.item(row, 0)
        title = item.title or item_url_label(item.url)
        if it0 is None or it0.text() != title:
            t.setItem(row, 0, QTableWidgetItem(title))

        w = t.cellWidget(row, 1)
        if w and hasattr(w, "chip"):
            w.chip.update_pair(*fmt_chip(item.fmt))

        w = t.cellWidget(row, 2)
        if w and hasattr(w, "chip"):
            w.chip.update_pair(*status_chip(item.status))

        ensure_progress(t, row, item).apply(item)

        speed = item.speed or "—"
        it4 = t.item(row, 4)
        if it4 is None or it4.text() != speed:
            t.setItem(row, 4, right_item(speed))

        eta = models.human_eta(item.eta if item.eta >= 0 else -1)
        it5 = t.item(row, 5)
        if it5 is None or it5.text() != eta:
            t.setItem(row, 5, right_item(eta))

        ensure_actions(t, row, item)

    # ------------------------------------------------------------------
    def _row_action(self, action: str, item_id: str):
        item = next((i for i in self.queue.items if i.id == item_id), None)
        if not item:
            return
        # row actions mutate terminal/busy state — the queue emits
        # item_updated / item_finished / item_failed / item_cancelled,
        # and those signals drive the (single) refresh, so no extra
        # _rebuild_table() here: the old code double-rebuilt on every
        # cancel/retry/remove, amplifying the flicker.
        if action == "cancel":
            self.queue.cancel_item(item_id)
        elif action == "retry":
            self.queue.retry_item(item_id)
            self.queue.pump()
        elif action == "open":
            self._open_folder(item)
        elif action == "remove":
            self.queue.remove_item(item_id)

    def _show_row_menu(self, pos):
        t = self.home.table
        row = t.rowAt(pos.y())
        if row < 0:
            return
        w = t.cellWidget(row, 6)
        item_id = getattr(w, "item_id", "") if w else ""
        item = next((i for i in self.queue.items if i.id == item_id), None)
        if not item:
            return
        menu = QMenu(self)
        act_open = menu.addAction("dir   open folder")
        act_copy = menu.addAction("cp    copy url")
        menu.addSeparator()
        act_retry = menu.addAction("[r]   retry")
        act_cancel = menu.addAction("[x]   cancel")
        act_remove = menu.addAction("rm    remove")
        menu.addSeparator()
        act_info = menu.addAction("info  details…")
        chosen = menu.exec_(t.viewport().mapToGlobal(pos))
        if chosen is None:
            return
        # signal-driven refresh: cancel/retry/remove mutate state and the
        # queue emits the update signals, which drive the single rebuild —
        # no direct _rebuild_table() calls here (avoids double repaints)
        if chosen == act_cancel:
            self.queue.cancel_item(item.id)
        elif chosen == act_copy:
            QGuiApplication.clipboard().setText(item.url)
            self.toast.show_message("url copied to clipboard", "info", 1400)
        elif chosen == act_retry:
            self.queue.retry_item(item.id)
            self.queue.pump()
        elif chosen == act_open:
            self._open_folder(item)
        elif chosen == act_remove:
            self.queue.remove_item(item.id)
        elif chosen == act_info:
            self._show_details(item)

    def _open_folder(self, item):
        target = item.final_path or item.folder
        p = Path(target)
        open_path(str(p.parent if p.suffix else p))

    def _show_details(self, item):
        d = QMessageBox(self)
        d.setIcon(QMessageBox.Information)
        d.setWindowTitle("job details")
        lines = [
            f"<b>title</b><br>{item.title or '—'}",
            f"<br><b>url</b><br>{item.url}",
            f"<br><b>fmt</b><br>{item.fmt.label}",
            f"<br><b>duration</b><br>{models.human_duration(item.duration)}",
            f"<br><b>status</b><br>{item.status.value}",
        ]
        if item.final_path:
            lines.append(f"<br><b>saved as</b><br>{item.final_path}")
        if item.error:
            lines.append(f"<br><b>error</b><br>{item.error}")
        d.setText("<br>".join(lines))
        d.exec_()

    # ------------------------------------------------------------------
    def _on_item_finished(self, item):
        self.toast.show_message(f"done: {short(item.title, 42)}", "ok")
        self.statusBar().showMessage(
            f"completed {self.queue.stats['done']} of {len(self.queue.items)}"
        )
        self._rebuild_table()

    def _on_item_failed(self, item):
        self.toast.show_message(f"fail: {short(item.error, 60)}", "err", 4500)
        self._rebuild_table()

    def _on_item_cancelled(self, item):
        self.statusBar().showMessage("cancelled")
        self._rebuild_table()

    def _clear_finished(self):
        n = self.queue.clear_finished()
        self.home.set_hint(f"# removed {n} finished row(s)")
        # clear_finished() already emitted item_updated for every removed
        # row (terminal status → full rebuild path); one explicit rebuild
        # keeps the table in step if no signal was delivered
        self._rebuild_table()

    # ------------------------------------------------------------------
    def _update_chips(self, *_):
        s = self.queue.stats
        self.home.chip_active.set_text(f"{s['active']} run")
        self.home.chip_done.set_text(f"{s['done']} done")
        self.home.chip_err.set_text(f"{s['errors']} fail")
        self._refresh_meta()

    def _refresh_meta(self):
        """Status-bar segments: job count · folder · phosphor."""
        folder = Path(self.settings.download_dir).name or self.settings.download_dir
        self._meta.setText(
            f"jobs {len(self.queue.items)}  ·  {folder}  ·  phosphor {self.settings.theme}"
        )

    def _save_settings(self, s):
        self.settings = config.ensure_defaults(s)
        config.save(self.settings)
        self.queue.MAX_ACTIVE = self.settings.max_concurrent
        self.queue.pump()
        if self.settings.ui_scale != self._applied_scale:
            self.toast.show_message(
                f"scale: {self.settings.ui_scale}% — restart ytgrab to apply",
                "info", 3600,
            )
        else:
            self.toast.show_message("settings saved", "ok", 1600)

    # ------------------------------------------------------------------
    def closeEvent(self, e) -> None:
        self._paint_timer.stop()
        if self.queue.workers:
            ret = QMessageBox.question(
                self, "jobs still running",
                "downloads are in progress.\nexit anyway?",
            )
            if ret != QMessageBox.Yes:
                e.ignore()
                return
        self.queue.shutdown()
        config.save(self.settings)
        e.accept()


# ---------------------------------------------------------------------------
def chip_widget(pair: tuple):
    """Chip inside a padded holder cell widget.

    The holder exposes its chip as ``holder.chip`` so the in-place row
    refresh can call chip.update_pair() — a no-op when the label didn't
    change, which keeps progress ticks free of polish/repaint cycles.
    """
    c = Chip(pair[0], pair[1])
    holder = QWidget()
    holder.chip = c
    h = QHBoxLayout(holder)
    h.setContentsMargins(theme.sp(10), 0, theme.sp(6), 0)
    h.addWidget(c)
    h.addStretch(1)
    return holder


