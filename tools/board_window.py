#!/usr/bin/env python3
"""Window for the Logic Board (run by board.py with the .venv python that has PyQt6-WebEngine).

  board_window.py URL [--title T]        a normal window; closing it = "paused" (board.py watches this process)
  board_window.py URL --snap             offscreen page for `board.py snap` (QT_QPA_PLATFORM=offscreen); the page
                                         posts its PNG to the server itself, board.py kills this process after
"""
import argparse
import os
import sys

try:
    from PyQt6.QtCore import QUrl, Qt
    from PyQt6.QtGui import QAction, QKeySequence
    from PyQt6.QtWidgets import QApplication, QMainWindow
    from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
    from PyQt6.QtWebEngineWidgets import QWebEngineView
except ImportError as e:  # pragma: no cover
    sys.stderr.write("PyQt6 WebEngine missing (%s). Install: pip install -r requirements.txt\n" % e)
    sys.exit(2)


class Page(QWebEnginePage):
    def javaScriptConsoleMessage(self, level, message, line, source):  # noqa: N802 (Qt API)
        if os.environ.get("BOARD_DEBUG"):
            sys.stderr.write("[js] %s (%s:%s)\n" % (message, source, line))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--title", default="Logic Board")
    ap.add_argument("--snap", action="store_true")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=900)
    a = ap.parse_args()
    if a.snap:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication(sys.argv[:1] + ["--disable-gpu"] if a.snap else sys.argv[:1])
    app.setApplicationName("Logic Board")
    view = QWebEngineView()
    page = Page(view)
    view.setPage(page)
    s = page.settings()
    s.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
    s.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, True)
    view.load(QUrl(a.url))
    if a.snap:
        view.resize(1400, 1000)
        view.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        view.show()
        return app.exec()
    win = QMainWindow()
    win.setWindowTitle(a.title + " - Logic Board")
    win.setCentralWidget(view)
    win.resize(a.width, a.height)
    page.titleChanged.connect(lambda t: win.setWindowTitle(t or a.title))
    for seq, fn in (("Ctrl+=", lambda: view.setZoomFactor(min(3.0, view.zoomFactor() + 0.1))),
                    ("Ctrl+-", lambda: view.setZoomFactor(max(0.4, view.zoomFactor() - 0.1))),
                    ("Ctrl+0", lambda: view.setZoomFactor(1.0))):
        act = QAction(win)
        act.setShortcut(QKeySequence(seq))
        act.triggered.connect(fn)
        win.addAction(act)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
