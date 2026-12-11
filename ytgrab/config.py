"""Persisted user settings (QSettings-free, plain JSON so tests stay simple)."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from . import paths


# allowed interface sizes, in percent
UI_SCALES = (90, 100, 115, 130)


@dataclass
class Settings:
    download_dir: str = ""
    default_format: str = "1080p"
    max_concurrent: int = 3
    theme: str = "green"
    ui_scale: int = 100

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict) -> "Settings":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        clean = {k: v for k, v in raw.items() if k in known}
        return cls(**clean)


def load() -> Settings:
    try:
        raw = json.loads(paths.config_file().read_text("utf-8"))
        return Settings.from_dict(raw if isinstance(raw, dict) else {})
    except (OSError, ValueError):
        return Settings()


def save(s: Settings) -> None:
    path = paths.config_file()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(s.to_dict(), indent=2), "utf-8")
    tmp.replace(path)


def ensure_defaults(s: Settings) -> Settings:
    """Fill blanks with sensible values on first launch.

    The theme set moved from {dark, light} to phosphor {green, amber} in
    v1.1; old values are migrated (dark→green, light→amber) so an existing
    profile keeps launching without a reset.
    """
    if not s.download_dir:
        s.download_dir = str(paths.default_download_dir())
    if s.default_format not in ("720p", "1080p", "mp3"):
        s.default_format = "1080p"
    s.max_concurrent = max(1, min(int(s.max_concurrent or 3), 8))
    s.theme = _migrate_theme(s.theme)
    try:
        scale = int(s.ui_scale)
    except (TypeError, ValueError):
        scale = 100
    s.ui_scale = scale if scale in UI_SCALES else 100
    return s


_LEGACY_THEME = {"dark": "green", "light": "amber"}


def _migrate_theme(t: str) -> str:
    if t in ("green", "amber"):
        return t
    return _LEGACY_THEME.get(t or "", "green")
