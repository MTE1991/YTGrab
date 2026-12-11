"""Queue manager: moves items through the pipeline and caps concurrency.

Emits Qt signals so the main window can refresh rows; owns the mapping
from item id → active worker so cancellation targets the right thread.
"""
from __future__ import annotations

from PyQt5.QtCore import QObject, pyqtSignal

from . import history, models
from .worker import DownloadWorker


class QueueManager(QObject):
    item_updated = pyqtSignal(object)      # row data changed
    item_finished = pyqtSignal(object)     # completed (history entry)
    item_failed = pyqtSignal(object)
    item_cancelled = pyqtSignal(object)
    active_changed = pyqtSignal(int)       # running worker count

    MAX_RECENT = 12

    def __init__(self, settings, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.items: list[models.DownloadItem] = []
        self.workers: dict[str, DownloadWorker] = {}
        self._history: list[models.DownloadItem] = load_history_guarded()
        self.paused = False   # when True, pump() starts nothing (tests, demos)
        self.stats = {
            "active": 0, "queued": 0, "done": 0,
            "errors": 0, "cancelled": 0, "bytes": 0,
        }
        self.recent: list[models.DownloadItem] = []  # most recent first
        self.MAX_ACTIVE = settings.max_concurrent
        self.max_concurrent_changed = False

    # ------------------------------------------------------------------
    # history persistence helpers
    # ------------------------------------------------------------------
    def history_entries(self) -> list[models.DownloadItem]:
        return list(self._history)

    def append_history(self, item: models.DownloadItem) -> None:
        self._history = history.add(self._history, item)
        self._save_history()

    def _save_history(self) -> None:
        try:
            history.save(self._history)
        except OSError:
            pass  # history is best-effort, never fatal

    def clear_history(self) -> None:
        self._history = []
        history.clear()
        self.active_changed.emit(len(self.workers))

    # ------------------------------------------------------------------
    # queue manipulation
    # ------------------------------------------------------------------
    def enqueue(self, url: str, fmt: models.Format, folder: str) -> models.DownloadItem:
        item = models.DownloadItem(url=url, fmt=fmt, folder=folder)
        self.items.append(item)
        self._refresh_stats()
        self.item_updated.emit(item)
        return item

    def enqueue_many(self, rows: list[tuple[str, models.Format, str]]) -> list:
        out = []
        for url, fmt, folder in rows:
            out.append(self.enqueue(url, fmt, folder))
        return out

    def cancel_item(self, item_id: str) -> bool:
        w = self.workers.get(item_id)
        if w:
            w.cancel()
            return True
        # queued (not yet started): mark cancelled immediately
        for it in self.items:
            if it.id == item_id and it.status is models.Status.QUEUED:
                it.apply_status(models.Status.CANCELLED)
                self.item_cancelled.emit(it)
                return True
        return False

    def remove_item(self, item_id: str) -> bool:
        """Remove a finished/cancelled/failed row from the queue list."""
        w = self.workers.get(item_id)
        if w:  # still running — caller should have cancelled first
            return False
        for i, it in enumerate(self.items):
            if it.id == item_id:
                if it.status.is_busy or it.status is models.Status.QUEUED:
                    return False
                del self.items[i]
                self._refresh_stats()
                self.item_updated.emit(it)
                return True
        return False

    def retry_item(self, item_id: str) -> bool:
        for it in self.items:
            if it.id == item_id and it.status in (
                models.Status.ERROR, models.Status.CANCELLED,
                models.Status.COMPLETED,
            ):
                it.status = models.Status.QUEUED
                it.error = ""
                it.progress = -1.0
                it.speed = ""
                it.eta = -1
                it.final_path = ""
                it.finished_at = 0.0
                self._refresh_stats()
                self.item_updated.emit(it)
                return True
        return False

    def clear_finished(self) -> int:
        keep, removed = [], []
        for it in self.items:
            if it.status in (models.Status.COMPLETED, models.Status.ERROR,
                             models.Status.CANCELLED):
                removed.append(it)
            else:
                keep.append(it)
        self.items = keep
        self._refresh_stats()
        for it in removed:
            self.item_updated.emit(it)
        return len(removed)

    # ------------------------------------------------------------------
    # pump: start queued items while below the concurrency cap
    # ------------------------------------------------------------------
    def pump(self) -> None:
        if self.paused:
            return
        started = 0
        for it in self.items:
            if len(self.workers) >= self.MAX_ACTIVE:
                break
            if it.status is not models.Status.QUEUED:
                continue
            self._start(it)
            started += 1
        if started or self.stats["active"] != len(self.workers):
            self._refresh_stats()

    def _start(self, item: models.DownloadItem) -> None:
        item.apply_status(models.Status.RESOLVING)
        w = DownloadWorker(item)
        w.resolved.connect(self._on_resolved)
        w.progressed.connect(self._on_progress)
        w.processing.connect(self._on_processing)
        w.finished_ok.connect(self._on_done)
        w.failed.connect(self._on_failed)
        w.cancelled.connect(self._on_cancelled)
        self.workers[item.id] = w
        self.item_updated.emit(item)
        w.start()

    def _on_resolved(self, item, title, duration):
        item.title = title or item.title
        item.duration = int(duration or 0)
        self.item_updated.emit(item)

    def _on_progress(self, item, pct, speed, eta, total, downloaded):
        if item.status is models.Status.RESOLVING:
            item.status = models.Status.DOWNLOADING
        item.apply_progress(pct, speed, int(eta), total, downloaded)
        self.item_updated.emit(item)

    def _on_processing(self, item):
        item.status = models.Status.PROCESSING
        item.progress = -1.0
        self.item_updated.emit(item)

    def _on_done(self, item, final_path):
        item.apply_status(models.Status.COMPLETED)
        item.final_path = final_path
        self.append_history(item)
        self._push_recent(item)
        self.workers.pop(item.id, None)
        self._refresh_stats()
        self.item_finished.emit(item)
        self.active_changed.emit(len(self.workers))
        self.pump()

    def _on_failed(self, item, msg):
        item.apply_status(models.Status.ERROR, msg)
        self.append_history(item)
        self._push_recent(item)
        # remove from active map so a retry can start a fresh thread
        self.workers.pop(item.id, None)
        self._refresh_stats()
        self.item_failed.emit(item)
        self.active_changed.emit(len(self.workers))
        self.pump()

    def _on_cancelled(self, item):
        item.apply_status(models.Status.CANCELLED)
        self.workers.pop(item.id, None)
        self._refresh_stats()
        self.item_cancelled.emit(item)
        self.active_changed.emit(len(self.workers))
    # NOTE: no pump() after cancel; a manual resume/pump continues the queue

    def _push_recent(self, item):
        self.recent.insert(0, item)
        self.recent = self.recent[: self.MAX_RECENT]

    def _refresh_stats(self) -> None:
        self.stats.update({
            "active": len(self.workers),
            "queued": sum(1 for i in self.items if i.status.is_pending),
            "done": sum(1 for i in self.items if i.status is models.Status.COMPLETED),
            "errors": sum(1 for i in self.items if i.status is models.Status.ERROR),
            "cancelled": sum(1 for i in self.items if i.status is models.Status.CANCELLED),
        })
        self.active_changed.emit(self.stats["active"])

    # ------------------------------------------------------------------
    def shutdown(self) -> None:
        for w in self.workers.values():
            w.cancel()
        for w in self.workers.values():
            if w.isRunning():
                w.wait(3000)
        self.workers.clear()


def load_history_guarded():
    """Import-time safe wrapper: a broken history file must not kill the app."""
    try:
        return history.load()
    except Exception:
        return []
