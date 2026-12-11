"""Background metadata probe thread (title preview / playlist expansion)."""
from __future__ import annotations

from PyQt5.QtCore import QThread, pyqtSignal

from .. import playlist as playlist_mod


class ProbeThread(QThread):
    """Extracts metadata for a URL without downloading.

    ``done`` fires with (entries, kind); ``failed`` fires with a message.
    """

    done = pyqtSignal(list, str)
    failed = pyqtSignal(str)

    def __init__(self, url: str, parent=None):
        super().__init__(parent)
        self.url = url

    def run(self):
        import yt_dlp
        try:
            if playlist_mod.is_playlist_url(self.url):
                entries, kind = playlist_mod.expand(self.url)
                self.done.emit(entries, kind)
                return
            info = yt_dlp.YoutubeDL({
                "quiet": True, "no_warnings": True, "skip_download": True,
                "socket_timeout": 15,
            }).extract_info(self.url, download=False) or {}
            entry = [{
                "url": self.url,
                "title": info.get("title") or "",
                "duration": int(info.get("duration") or 0),
            }]
            self.done.emit(entry, "video")
        except yt_dlp.utils.DownloadError as e:
            self.failed.emit(first_line(str(e)))
        except Exception as e:  # noqa: BLE001
            self.failed.emit(first_line(str(e) or e.__class__.__name__))


def first_line(msg: str, limit: int = 200) -> str:
    msg = (msg or "").strip()
    return (msg.splitlines()[0] if msg else "")[:limit]
