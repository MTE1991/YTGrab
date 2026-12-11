"""Playlist helpers: detect playlist URLs and expand them into entries.

Used by the "paste playlist" flow: the GUI calls :func:`expand` which probes
the URL once (flat extraction) and returns a list of (url, title, duration)
tuples.  Falls back to the single-video form when the URL is not a playlist.
"""
from __future__ import annotations

import re

_WATCH_LIST = re.compile(r"[?&]list=([A-Za-z0-9_-]+)")
_WATCH_ID = re.compile(r"[?&]v=([A-Za-z0-9_-]{11})")
_SHORTS = re.compile(r"^https?://(?:www\.|m\.)?youtube\.com/shorts/([A-Za-z0-9_-]{11})", re.I)
_YTBE = re.compile(r"^https?://youtu\.be/([A-Za-z0-9_-]{11})", re.I)


def is_playlist_url(url: str) -> bool:
    return bool(_WATCH_LIST.search(url or ""))


def looks_like_youtube(url: str) -> bool:
    u = (url or "").lower()
    return ("youtube.com/" in u or "youtu.be/" in u) and u.startswith("http")


def extract_video_id(url: str) -> str:
    m = _SHORTS.match(url or "") or _YTBE.match(url or "")
    if m:
        return m.group(1)
    m = _WATCH_ID.search(url or "")
    if m:
        return m.group(1)
    return ""


def normalize(url: str) -> str:
    """Best-effort canonical watch URL (drops timestamps/playlist params)."""
    vid = extract_video_id(url)
    if vid:
        return f"https://www.youtube.com/watch?v={vid}"
    return url.strip()


def expand(url: str, limit: int = 0) -> tuple[list[dict], str]:
    """Return (entries, kind) where kind ∈ {"playlist", "video"}.

    Each entry: {"url", "title", "duration"}.  ``limit`` caps the number of
    entries (0 = unlimited).  Raises yt_dlp.DownloadError on bad URLs.
    """
    import yt_dlp

    if not is_playlist_url(url):
        return [], "video"

    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": "in_playlist",
        "playlistend": limit or None,
        "socket_timeout": 15,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False) or {}

    entries = []
    for e in info.get("entries") or []:
        if not e:
            continue
        eid = e.get("id") or ""
        if not eid:
            continue
        entries.append({
            "url": f"https://www.youtube.com/watch?v={eid}",
            "title": e.get("title") or eid,
            "duration": int(e.get("duration") or 0),
        })
    if limit:
        entries = entries[:limit]
    return entries, "playlist"
