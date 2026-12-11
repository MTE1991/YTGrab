"""yt-dlp bridge: format presets, metadata probe, download invocation.

Pure functions + a thin progress-hook adapter — deliberately free of any
Qt dependency so the engine can be unit-tested headlessly.
"""
from __future__ import annotations

from typing import Any, Callable, Optional

from . import models

ProgressHook = Callable[[dict], None]

# FFMPEG_MISSING is set by main.py at startup; a nicer message than letting
# yt-dlp fail with a cryptic ffmpeg error when extracting MP3.
FFMPEG_MISSING = False


def ydl_format(fmt: models.Format) -> str:
    """Selector strings, ordered so yt-dlp degrades instead of failing."""
    if fmt is models.Format.MP3:
        return "bestaudio/best"
    h = 720 if fmt is models.Format.P720 else 1080
    return (
        f"bestvideo[height<={h}]+bestaudio/"
        f"best[height<={h}]/"
        "best"
    )


def build_opts(item: models.DownloadItem, *,
               progress_hooks: list[ProgressHook],
               quiet: bool = True,
               playlist_items: Optional[str] = None) -> dict[str, Any]:
    """Assemble the yt-dlp options dict for one download item."""
    opts: dict[str, Any] = {
        "outtmpl": {"default": f"{item.folder}/%(title)s [%(id)s].%(ext)s"},
        "progress_hooks": progress_hooks,
        "noprogress": True,          # we render our own bar
        "quiet": quiet,
        "no_warnings": quiet,
        "noplaylist": True,          # a URL pointing at a video stays a video
        "windowsfilenames": True,    # cross-platform-safe filenames
        "restrictfilenames": False,
        "overwrites": False,         # resume part-files instead of restarting
        "retries": 5,
        "fragment_retries": 5,
        "socket_timeout": 20,
        "concurrent_fragment_downloads": 4,
        # keep .part files on cancel/interrupt so a retry resumes
        "nopart": False,
        "continuedl": True,
    }
    if playlist_items:
        opts["noplaylist"] = False
        opts["playlist_items"] = playlist_items
    if fmt_opts := _format_opts(item.fmt):
        opts.update(fmt_opts)
    return opts


def _format_opts(fmt: models.Format) -> dict[str, Any]:
    if fmt is models.Format.MP3:
        return {
            "format": ydl_format(fmt),
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "0",   # VBR best; ffmpeg maps this to ~245kbps
            }],
        }
    return {
        "format": ydl_format(fmt),
        "merge_output_format": "mp4",
        "postprocessors": [{                   # embed metadata into the mp4
            "key": "FFmpegMetadata",
            "add_metadata": True,
        }],
    }


def probe(url: str, *, playlist: bool = False,
          playlist_items: Optional[str] = None,
          timeout_ms: int = 0) -> dict[str, Any]:
    """Fetch metadata only (no download).  Raises yt_dlp.DownloadError on bad URLs.

    Returns an info dict with at least: title, duration, and either a
    playlist entry count (playlists) or stream formats for the given video.
    Never performs network media downloads, so it is safe to use for the
    pre-flight title preview in the UI.
    """
    import yt_dlp

    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": not playlist,
        "skip_download": True,
        "extract_flat": "in_playlist",   # cheap: no per-entry page fetch
        "socket_timeout": 15,
        "retries": 2,
    }
    if playlist_items:
        opts["playlist_items"] = playlist_items
    if timeout_ms:
        opts["socket_timeout"] = max(5, timeout_ms // 1000)
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    return info or {}


# ---------------------------------------------------------------------------
# progress hook → (percent, speed_str, eta_s, total_str, downloaded_str)
# ---------------------------------------------------------------------------

def _round(n: float, nd: int = 1) -> float:
    return round(n, nd)


def parse_hook(status: dict) -> tuple[float, str, int, str, str]:
    """Translate a yt-dlp progress-hook dict into display values."""
    if status.get("status") != "downloading":
        return -1.0, "", -1, "", ""
    total = status.get("total_bytes") or status.get("total_bytes_estimate") or 0
    got = status.get("downloaded_bytes") or 0
    pct = (_round(got * 100.0 / total, 1) if total else
           _round(status.get("fragment_index", 0) * 100.0 /
                  max(1, status.get("fragment_count", 1)), 1))
    speed = status.get("speed") or 0
    eta = int(status.get("eta") or -1)
    return pct, models.human_speed(speed), eta, \
        models.human_bytes(total), models.human_bytes(got)
