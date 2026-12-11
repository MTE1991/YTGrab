"""Download history: JSON-backed list of finished (or failed) items.

The GUI thread is the only writer, so no locking is required.  A size cap
keeps the file from growing forever.
"""
from __future__ import annotations

import json
import time
from typing import Iterable

from . import models, paths

MAX_ENTRIES = 500


def _entry_to_item(e: dict) -> models.DownloadItem:
    return models.DownloadItem(
        url=e.get("url", ""),
        fmt=models.Format(e.get("fmt", "1080p")),
        folder=e.get("folder", ""),
        title=e.get("title", ""),
        status=models.Status(e.get("status", "completed")),
        progress=e.get("progress", -1.0),
        error=e.get("error", ""),
        final_path=e.get("final_path", ""),
        duration=e.get("duration", 0),
        added_at=e.get("added_at", time.time()),
        finished_at=e.get("finished_at", 0.0),
        id=e.get("id", ""),
    )


def load() -> list[models.DownloadItem]:
    try:
        raw = json.loads(paths.history_file().read_text("utf-8"))
        if not isinstance(raw, list):
            return []
        return [_entry_to_item(e) for e in raw if isinstance(e, dict)]
    except (OSError, ValueError):
        return []


def _item_to_entry(item: models.DownloadItem) -> dict:
    return {
        "id": item.id,
        "url": item.url,
        "fmt": item.fmt.value,
        "folder": item.folder,
        "title": item.title,
        "status": item.status.value,
        "progress": round(item.progress, 1),
        "error": item.error[:500],
        "final_path": item.final_path,
        "duration": item.duration,
        "added_at": item.added_at,
        "finished_at": item.finished_at,
    }


def save(items: Iterable[models.DownloadItem]) -> None:
    entries = [_item_to_entry(i) for i in items]
    entries = entries[-MAX_ENTRIES:]
    path = paths.history_file()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(entries, indent=2), "utf-8")
    tmp.replace(path)


def add(items: list[models.DownloadItem], finished: models.DownloadItem) -> list:
    """Append a finished item to the running list (keeps newest last)."""
    items = [i for i in items if i.id != finished.id]
    items.append(finished)
    return items[-MAX_ENTRIES:]


def clear() -> None:
    try:
        paths.history_file().unlink()
    except OSError:
        pass
