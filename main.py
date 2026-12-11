#!/usr/bin/env python3
"""YTGrab — modern YouTube video/audio downloader.

Run:  python main.py
"""
from __future__ import annotations

import sys


def main() -> int:
    from PyQt5.QtWidgets import QApplication

    from ytgrab import config
    from ytgrab.ui.icon import build_qicon
    from ytgrab.ui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("YTGrab")
    app.setOrganizationName("YTGrab")
    app.setWindowIcon(build_qicon())

    settings = config.ensure_defaults(config.load())
    win = MainWindow(settings)  # applies theme + builds all pages
    win.show()
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
