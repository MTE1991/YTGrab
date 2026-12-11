"""Tiny animation helpers (opacity fades)."""
from __future__ import annotations

from PyQt5.QtCore import QPropertyAnimation, QEasingCurve
from PyQt5.QtWidgets import QGraphicsOpacityEffect


def fade_in(widget, msec: int = 200) -> QPropertyAnimation:
    """Fade a widget in from 0 → 1 opacity."""
    if widget.graphicsEffect() is None or not isinstance(
        widget.graphicsEffect(), QGraphicsOpacityEffect
    ):
        eff = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(eff)
    eff = widget.graphicsEffect()
    eff.setOpacity(0.0)
    anim = QPropertyAnimation(eff, b"opacity", widget)
    anim.setDuration(msec)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.OutCubic)
    anim.start(QPropertyAnimation.DeleteWhenStopped)
    return anim
