"""About page rendered as a unix man page + ASCII banner."""
from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QFrame, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

from .. import __version__
from . import theme

BANNER = r"""__   __  _____    ____   ____      _     ____
\ \ / / |_   _|  / ___| |  _ \    / \   | __ )
 \ V /    | |   | |  _  | |_) |  / _ \  |  _ \
  | |     | |   | |_| | |  _ <  / ___ \ | |_) |
  |_|     |_|    \____| |_| \_\ /_/  \_ |____/
"""

MAN_PAGE = """YTGRAB(1)                     User Commands                    YTGRAB(1)

NAME
       ytgrab - download youtube videos and audio

SYNOPSIS
       $ ytgrab <url> [fmt: 720p|1080p|mp3] [dir: /path]

DESCRIPTION
       Grabs videos in 720p or 1080p (merged to mp4) or extracts the
       audio track as mp3.  Runs a live job queue with parallel workers,
       resumable transfers and a searchable history.

OPTIONS
       fmt:      720p · 1080p · mp3 (default 1080p)
       dir:      save folder (remembered between sessions)
       jobs:     parallel downloads, 1-8

FILES
       ~/.ytgrab/config.json      settings
       ~/.ytgrab/history.json     finished jobs

SEE ALSO
       yt-dlp(1), ffmpeg(1)

AUTHOR
       ytgrab v{ver}

NOTES
       Download only content you own or that is licensed for reuse.
       You are responsible for complying with YouTube's Terms of Service.

YTGRAB v{ver}                      December 2026                 YTGRAB(1)"""


class AboutPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(theme.sp(24), theme.sp(22), theme.sp(24), theme.sp(14))
        lay.setSpacing(0)

        # the man page can outgrow the window — keep it scrollable
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(theme.sp(12))

        card = QFrame()
        card.setObjectName("card")
        inner = QVBoxLayout(card)
        inner.setContentsMargins(theme.sp(22), theme.sp(20), theme.sp(22), theme.sp(20))
        inner.setSpacing(theme.sp(14))

        banner = QLabel(BANNER)
        banner.setObjectName("banner")
        sub = QLabel(f"ytgrab v{__version__} — a retro unix terminal downloader")
        sub.setObjectName("comment")
        inner.addWidget(banner)
        inner.addWidget(sub)

        man = QLabel(MAN_PAGE.format(ver=__version__))
        man.setObjectName("dim")
        man.setTextInteractionFlags(Qt.TextSelectableByMouse)
        inner.addWidget(man)

        bl.addWidget(card)
        bl.addStretch(1)
        scroll.setWidget(body)
        lay.addWidget(scroll)
