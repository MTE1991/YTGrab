"""QThread-based download worker.

One worker per active download.  Signals are emitted from the worker thread
but received on the GUI thread via queued connections — the standard Qt
pattern for keeping the UI responsive.
"""
from __future__ import annotations

from PyQt5.QtCore import QThread, pyqtSignal

from . import engine, models


class WorkerInterrupted(Exception):
    """Raised inside yt-dlp hooks to unwind a cancelled download."""


class DownloadWorker(QThread):
    resolved = pyqtSignal(object, str, int)           # item, title, duration
    progressed = pyqtSignal(object, float, str, int, str, str)
    processing = pyqtSignal(object)
    finished_ok = pyqtSignal(object, str)             # item, final_path
    failed = pyqtSignal(object, str)
    cancelled = pyqtSignal(object)

    def __init__(self, item: models.DownloadItem, parent=None) -> None:
        super().__init__(parent)
        self.item = item
        self._cancel = False
        self._final_path = ""
        self._meta: dict = {}

    # -- thread-safe control ------------------------------------------
    def cancel(self) -> None:
        self._cancel = True

    def _hook(self, d: dict) -> None:
        if self._cancel and d.get("status") == "downloading":
            raise WorkerInterrupted()
        if d.get("status") == "downloading":
            pct, speed, eta, total, got = engine.parse_hook(d)
            self.progressed.emit(self.item, pct, speed, eta, total, got)
        elif d.get("status") == "finished":
            # stream done; ffmpeg merge/convert comes next
            self.processing.emit(self.item)

    def _meta_hook(self, d: dict) -> None:
        if self._cancel and d.get("status") == "downloading":
            raise WorkerInterrupted()

    def run(self) -> None:
        item = self.item
        import yt_dlp  # local import: importing in main thread is safer

        def _maybe_cancel() -> None:
            if self._cancel:
                raise WorkerInterrupted()

        # ---- resolve metadata (title preview + format existence) -------
        try:
            self.resolved.emit(item, "", item.duration)
            info = yt_dlp.YoutubeDL({
                "quiet": True, "no_warnings": True, "noplaylist": True,
                "skip_download": True, "socket_timeout": 15,
            }).extract_info(item.url, download=False) or {}

            self._meta = info
            title = info.get("title") or self._guess_title(item.url)
            duration = int(info.get("duration") or 0)
            item.title = title
            item.duration = duration
            self.resolved.emit(item, title, duration)
            _maybe_cancel()

            # ---- build options and run --------------------------------
            hooks = [self._hook]
            opts = engine.build_opts(item, progress_hooks=hooks)
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([item.url])

            final = self._final_path or self._resolve_final(info, item)
            self.finished_ok.emit(item, final)
        except WorkerInterrupted:
            self.cancelled.emit(item)
        except yt_dlp.utils.DownloadError as e:
            msg = self._friendly(str(e))
            item.error = msg
            self.failed.emit(item, msg)
        except Exception as e:  # noqa: BLE001 - surfaced to the user row
            msg = self._friendly(str(e) or e.__class__.__name__)
            item.error = msg
            self.failed.emit(item, msg)

    # ------------------------------------------------------------------
    def _guess_title(self, url: str) -> str:
        # used only when extraction returned no title (rare); keeps
        # the queue row readable instead of blank
        try:
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(url).query)
            if q.get("v"):
                return f"YouTube {q['v'][0]}"
        except Exception:
            pass
        return item_url_label(self.item.url)

    def _resolve_final(self, info: dict, item: models.DownloadItem) -> str:
        """Prefer the file yt-dlp actually wrote (post-processor may rename)."""
        if self._final_path:
            return self._final_path
        pp = info.get("requested_downloads") or []
        if pp:
            return pp[0].get("filepath") or ""
        folder = item.folder
        title = info.get("title") or item.title
        ext = "mp3" if item.fmt is models.Format.MP3 else "mp4"
        return f"{folder}/{title} [{info.get('id','')}].{ext}"

    def _friendly(self, msg: str) -> str:
        return engine_friendly(msg)


def item_url_label(url: str) -> str:
    """Short URL label for table rows / history."""
    url = url.strip()
    if "list=" in url:
        return "Playlist " + url.split("list=")[-1].split("&")[0]
    if "v=" in url:
        return url.split("v=")[-1].split("&")[0]
    return url[:60]


def engine_friendly(msg: str) -> str:
    """Map raw yt-dlp errors onto human-readable messages."""
    m = msg.lower()
    if "ffmpeg" in m and ("found" in m or "installed" in m):
        return "This format requires FFmpeg. Install FFmpeg and try again."
    if "private video" in m:
        return "This video is private."
    if "members-only" in m or "join this channel" in m:
        return "Members-only video."
    if "age" in m and "confirm" in m:
        return "Age-restricted video; sign in required."
    if "unavailable" in m:
        return "Video unavailable (removed or region-locked)."
    if "copyright" in m:
        return "Blocked by a copyright claim."
    if "404" in m or "not found" in m:
        return "Not found on YouTube."
    if "sign in" in m or "login" in m or "cookie" in m:
        return "YouTube is asking to sign in. Try again later or use cookies."
    if "get faster" in m or "throttle" in m or "429" in m:
        return "YouTube throttled the transfer (rate limit). Try again later."
    if "timed out" in m or "timeout" in m:
        return "Connection timed out. Check your network and try again."
    return msg.strip().splitlines()[0][:300] if msg else "Download failed."
