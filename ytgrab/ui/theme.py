"""Phosphor palettes + terminal stylesheet.

Two themes modelled on classic CRT phosphors: P1 green (#5cffa0) and P3
amber (#ffb42e).  Everything else in the app is monochrome-on-black with
inverse-video highlights — the UI stays square-cornered, monospaced and
free of rounded widgets, like a Unix workstation.

The restyle keeps that grammar but adds a quiet type scale (17 / 13 / 12 /
11 px), hairline rules and a two-level surface stack, so pages read in a
clear order instead of one flat wall of 13px text.
"""
from __future__ import annotations

import re

# current UI scale factor, set by apply(); 1.0 = 100%
_SCALE = 1.0
# palette installed by apply(), used by widgets that paint themselves
_CURRENT = None

GREEN = {
    "name": "green",
    "phosphor": "#5cffa0",
    # surfaces: window < surface < card < card_alt
    "window": "#050a06",
    "surface": "#070d08",
    "card": "#091009",
    "card_alt": "#0c160c",
    "input": "#030803",
    "input_focus": "#0d1a0d",
    "header_bg": "#0b140c",
    "row_alt": "#081009",
    "row_hover": "#123021",
    "border": "#1d5a2b",
    "rule": "#1a3b23",
    "border_soft": "#14401f",
    # text hierarchy: bright / mid / dim
    "text": "#5cffa0",
    "muted": "#40c47c",
    "faint": "#2e8f5c",
    # inverse video
    "accent": "#5cffa0",
    "accent_hover": "#7dffb8",
    "accent_down": "#47e089",
    "on_accent": "#04140a",
    # ANSI-ish accents (errors are never phosphor-coloured)
    "ok": "#5cffa0",
    "err": "#ff7b6b",
    "warn": "#ffd24a",
    "info": "#7ad7ff",
    # misc
    "table_sel": "#1d5a2b",
    "scroll": "#14401f",
    "tooltip": "#0a1a0e",
}

AMBER = {
    "name": "amber",
    "phosphor": "#ffb42e",
    "window": "#0a0805",
    "surface": "#0c0a06",
    "card": "#120e08",
    "card_alt": "#191309",
    "input": "#0d0a05",
    "input_focus": "#1a1509",
    "header_bg": "#16110a",
    "row_alt": "#110d07",
    "row_hover": "#33260d",
    "border": "#6b4d16",
    "rule": "#4a3612",
    "border_soft": "#4a360f",
    "text": "#ffc35f",
    "muted": "#d6a04a",
    "faint": "#a67c31",
    "accent": "#ffb42e",
    "accent_hover": "#ffcc66",
    "accent_down": "#e09f26",
    "on_accent": "#140d04",
    "ok": "#ffc35f",
    "err": "#ff7b6b",
    "warn": "#fff08e",
    "info": "#7ad7ff",
    "table_sel": "#3a2a10",
    "scroll": "#3a2a10",
    "tooltip": "#1a1408",
}

PALETTES = {p["name"]: p for p in (GREEN, AMBER)}

MONO_STACK = '"DejaVu Sans Mono","Liberation Mono","Noto Sans Mono","Consolas","Menlo",monospace'


def _template(p: dict) -> str:
    """Unscaled QSS for one phosphor palette."""
    return f"""
* {{
    font-family: {MONO_STACK};
    font-size: 13px;
}}
QMainWindow, QDialog {{
    background: {p['window']};
}}
QScrollArea {{
    background: transparent;
    border: none;
}}
QFrame#card {{
    background: {p['card']};
    border: 1px solid {p['border_soft']};
}}
/* hairline rule: a 1px frame, used as a section divider */
QFrame#rule {{
    background: {p['rule']};
    border: none;
    min-height: 1px;
    max-height: 1px;
}}

/* ---------- text scale ---------- */
QLabel {{
    color: {p['text']};
    background: transparent;
}}
QLabel#h1 {{ font-size: 17px; font-weight: 800; }}
QLabel#h2 {{ font-size: 12px; font-weight: 800; }}
QLabel#key  {{ color: {p['muted']}; font-size: 12px; font-weight: 700; }}
QLabel#dim    {{ color: {p['muted']}; }}
QLabel#comment {{ color: {p['faint']}; font-size: 12px; }}
QLabel#faint  {{ color: {p['faint']}; }}
QLabel#bright {{ color: {p['text']}; font-weight: 700; }}
QLabel#bar    {{ color: {p['text']}; font-weight: 700; }}
QLabel#barDim {{ color: {p['faint']}; }}
QLabel#empty  {{ color: {p['faint']}; padding: 22px 0; }}
QLabel#banner {{
    background: {p['input']};
    border: 1px solid {p['border_soft']};
    padding: 14px 16px;
    font-size: 15px;
}}

/* ---------- line edits ---------- */
QLineEdit {{
    background: {p['input']};
    color: {p['text']};
    border: 1px solid {p['rule']};
    padding: 7px 10px;
    font-size: 13px;
    selection-background-color: {p['accent']};
    selection-color: {p['on_accent']};
}}
QLineEdit:hover {{ border-color: {p['border']}; }}
QLineEdit:focus {{
    border: 1px solid {p['text']};
    background: {p['input_focus']};
}}
QLineEdit#folderInput {{
    padding: 6px 8px;
    font-size: 12px;
    color: {p['muted']};
}}

/* ---------- buttons ---------- */
QPushButton {{
    background: transparent;
    color: {p['muted']};
    border: 1px solid {p['rule']};
    padding: 6px 14px;
    min-height: 18px;
    font-weight: 700;
}}
QPushButton:hover {{
    color: {p['text']};
    border-color: {p['muted']};
    background: {p['card_alt']};
}}
QPushButton:pressed {{ background: {p['border_soft']}; color: {p['text']}; }}
QPushButton:disabled {{ color: {p['faint']}; border-color: {p['border_soft']}; }}
QPushButton:focus {{ border-color: {p['muted']}; }}

QPushButton#primaryBtn {{
    background: {p['accent']};
    color: {p['on_accent']};
    border: 1px solid {p['accent']};
    font-weight: 800;
}}
QPushButton#primaryBtn:hover {{ background: {p['accent_hover']}; border-color: {p['accent_hover']}; }}
QPushButton#primaryBtn:pressed {{ background: {p['accent_down']}; border-color: {p['accent_down']}; }}
QPushButton#primaryBtn:disabled {{ background: {p['border_soft']}; color: {p['faint']}; border-color: {p['border_soft']}; }}

QPushButton#ghostBtn {{
    background: transparent;
    color: {p['muted']};
    border: 1px dashed {p['border']};
}}
QPushButton#ghostBtn:hover {{ color: {p['text']}; border: 1px solid {p['muted']}; }}

/* flat text buttons — hover is classic inverse video */
QPushButton#iconBtn, QPushButton#termBtn {{
    background: transparent;
    border: none;
    color: {p['muted']};
    padding: 4px 6px;
}}
QPushButton#iconBtn:hover, QPushButton#termBtn:hover {{
    background: {p['text']};
    color: {p['window']};
}}
QPushButton#iconBtn:pressed, QPushButton#termBtn:pressed {{
    background: {p['muted']};
    color: {p['window']};
}}

/* ---------- pills ---------- */
QPushButton#pill {{
    background: transparent;
    border: 1px solid {p['rule']};
    color: {p['muted']};
    padding: 6px 0;
    font-weight: 800;
}}
QPushButton#pill:hover {{ color: {p['text']}; border-color: {p['border']}; }}
QPushButton#pill:checked {{
    background: {p['accent']};
    color: {p['on_accent']};
    border-color: {p['accent']};
}}

/* ---------- sidebar nav ---------- */
QPushButton#navBtn {{
    background: transparent;
    border: none;
    border-left: 3px solid transparent;
    color: {p['muted']};
    text-align: left;
    padding: 7px 10px;
    font-weight: 700;
}}
QPushButton#navBtn:hover {{ color: {p['text']}; background: {p['card_alt']}; }}
QPushButton#navBtn[active="true"] {{
    background: {p['accent']};
    color: {p['on_accent']};
    border-left: 3px solid {p['window']};
}}

/* ---------- chips (flat text tags) ---------- */
QLabel#chip       {{ color: {p['muted']}; padding: 1px 0; }}
QLabel#chipDim    {{ color: {p['faint']}; padding: 1px 0; }}
QLabel#chipBright {{ color: {p['text']}; font-weight: 800; padding: 1px 0; }}
QLabel#chipOk     {{ color: {p['ok']}; font-weight: 800; padding: 1px 0; }}
QLabel#chipErr    {{ color: {p['err']}; font-weight: 800; padding: 1px 0; }}
QLabel#chipWarn   {{ color: {p['warn']}; padding: 1px 0; }}
QLabel#chipInv {{
    background: {p['accent']};
    color: {p['on_accent']};
    font-weight: 800;
    padding: 1px 5px;
}}

/* ---------- tables ---------- */
QTableWidget {{
    background: transparent;
    border: none;
    alternate-background-color: {p['row_alt']};
    color: {p['text']};
    gridline-color: transparent;
    selection-background-color: {p['table_sel']};
    selection-color: {p['text']};
    outline: none;
}}
QTableWidget::item {{ border: none; padding: 0 10px; }}
QTableWidget::item:hover {{ background: {p['row_hover']}; }}
QTableWidget::item:selected {{ background: {p['table_sel']}; color: {p['text']}; }}
QHeaderView {{
    background: transparent;
    border: none;
}}
QHeaderView::section {{
    background: {p['header_bg']};
    color: {p['muted']};
    border: none;
    border-bottom: 1px solid {p['border']};
    border-right: 1px solid {p['border_soft']};
    padding: 8px 10px;
    font-size: 11px;
    font-weight: 700;
}}
QTableCornerButton::section {{
    background: {p['header_bg']};
    border: none;
    border-bottom: 1px solid {p['border']};
}}

/* ---------- toast ---------- */
#toastTerm {{ background: transparent; border: none; }}
#toastBar {{ background: {p['accent']}; }}
#toastMsg {{ color: {p['text']}; font-size: 12px; font-weight: 600; background: transparent; }}
#toastTag {{ font-weight: 800; font-size: 12px; background: transparent; }}
#toastTag[kind="ok"]   {{ color: {p['ok']}; }}
#toastTag[kind="err"]  {{ color: {p['err']}; }}
#toastTag[kind="warn"] {{ color: {p['warn']}; }}
#toastTag[kind="info"] {{ color: {p['info']}; }}

/* ---------- scrollbars (square, quiet) ---------- */
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {p['rule']}; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {p['border']}; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {p['rule']}; min-width: 30px; }}
QScrollBar::handle:horizontal:hover {{ background: {p['border']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

/* ---------- misc ---------- */
QToolTip {{
    background: {p['tooltip']};
    color: {p['text']};
    border: 1px solid {p['border']};
    padding: 5px 8px;
    font-size: 12px;
}}
QStatusBar {{
    background: {p['window']};
    color: {p['faint']};
    border-top: 1px solid {p['border_soft']};
    font-size: 11px;
    padding: 2px 6px;
}}
QStatusBar::item {{ border: none; }}
QCheckBox {{ color: {p['text']}; spacing: 8px; background: transparent; }}
QCheckBox::indicator {{
    width: 13px; height: 13px;
    border: 1px solid {p['border']};
    background: {p['input']};
}}
QCheckBox::indicator:checked {{ background: {p['accent']}; border-color: {p['accent']}; }}
QSpinBox {{
    background: {p['input']};
    border: 1px solid {p['rule']};
    padding: 6px 8px;
    color: {p['text']};
}}
QSpinBox:focus {{ border-color: {p['text']}; }}
QSpinBox::up-button, QSpinBox::down-button {{
    background: {p['card_alt']};
    border: none;
    border-left: 1px solid {p['rule']};
    width: 18px;
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
    background: {p['border_soft']};
}}
QMenu {{
    background: {p['card']};
    border: 1px solid {p['border']};
    padding: 4px;
    color: {p['text']};
}}
QMenu::item {{ padding: 6px 22px 6px 12px; }}
QMenu::item:selected {{ background: {p['table_sel']}; }}
QMenu::item:disabled {{ color: {p['faint']}; background: transparent; }}
QMenu::separator {{ height: 1px; background: {p['border_soft']}; margin: 4px 8px; }}
"""


_PX = re.compile(r"(?<![\w.])(\d+)px")


def _rescale(css: str, scale: float) -> str:
    """Multiply every px length by ``scale``; 1px hairlines stay 1px."""
    if scale == 1.0:
        return css

    def rep(m: "re.Match") -> str:
        n = int(m.group(1))
        if n <= 1:
            return "1px"
        return f"{max(1, round(n * scale))}px"

    return _PX.sub(rep, css)


def stylesheet(p: dict, scale: float = 1.0) -> str:
    """Full application QSS for one phosphor palette at a scale factor."""
    return _rescale(_template(p), scale)


def sp(n: float) -> int:
    """Scale a widget metric (px at 100%) by the active UI scale."""
    return max(1, int(round(n * _SCALE)))


def current() -> dict:
    """The palette that apply() installed last."""
    return _CURRENT or GREEN


def apply(app, theme: str, scale: int = 100) -> dict:
    """Install the stylesheet for ``theme`` (green/amber) at ``scale`` percent.

    Returns the palette.
    """
    global _SCALE, _CURRENT
    p = PALETTES.get(theme, GREEN)
    _CURRENT = p
    _SCALE = max(0.5, min(2.0, (scale or 100) / 100.0))
    app.setStyle("Fusion")
    app.setStyleSheet(stylesheet(p, _SCALE))
    return p
