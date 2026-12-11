"""Core data model: download items, statuses, and humanising helpers."""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum


class Format(str, Enum):
    """The three quality presets offered in the UI."""

    P720 = "720p"
    P1080 = "1080p"
    MP3 = "mp3"

    @property
    def label(self) -> str:
        return {"720p": "720p HD", "1080p": "1080p Full HD", "mp3": "MP3 audio"}[self.value]


class Status(str, Enum):
    QUEUED = "queued"
    RESOLVING = "resolving"
    DOWNLOADING = "downloading"
    PROCESSING = "processing"
    COMPLETED = "completed"
    ERROR = "error"
    CANCELLED = "cancelled"

    @property
    def is_busy(self) -> bool:
        return self in (Status.RESOLVING, Status.DOWNLOADING, Status.PROCESSING)

    @property
    def is_pending(self) -> bool:
        return self is Status.QUEUED


@dataclass
class DownloadItem:
    """One row of the download queue (shared by UI table and history)."""

    url: str
    fmt: Format
    folder: str
    title: str = ""
    status: Status = Status.QUEUED
    progress: float = -1.0          # -1 = indeterminate (post-processing)
    speed: str = ""
    eta: int = -1                   # seconds; -1 unknown
    total: str = ""
    downloaded: str = ""
    error: str = ""
    final_path: str = ""
    duration: int = 0               # seconds, from probe
    added_at: float = field(default_factory=time.time)
    finished_at: float = 0.0
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])

    # -- mutations used by the GUI thread when worker signals arrive --------
    def apply_status(self, status: Status, error: str = "") -> None:
        self.status = status
        if status is Status.COMPLETED:
            self.progress = 100.0
            self.finished_at = time.time()
        if error:
            self.error = error

    def apply_progress(self, pct: float, speed: str, eta: int,
                       total: str, downloaded: str) -> None:
        self.progress = pct
        self.speed = speed
        self.eta = eta
        self.total = total
        self.downloaded = downloaded


# --------------------------------------------------------------------------
# Humanising helpers (shared by queue table, history table and toasts)
# --------------------------------------------------------------------------

def human_bytes(n) -> str:
    if not n or n < 0:
        return "—"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024
    return "?"


def human_speed(bps) -> str:
    if not bps or bps <= 0:
        return ""
    return f"{human_bytes(bps)}/s"


def human_eta(seconds) -> str:
    if seconds is None or seconds < 0:
        return "—"
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds}s"
    m, s = divmod(seconds, 60)
    if m < 60:
        return f"{m}m {s:02d}s"
    h, m = divmod(m, 60)
    return f"{h}h {m:02d}m"


def human_duration(seconds) -> str:
    if not seconds:
        return "—"
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
