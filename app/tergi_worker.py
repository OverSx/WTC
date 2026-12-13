"""One isolated public catalog page. JSON result only; no user browser profile."""
import json
import re
import sys

from PySide6.QtCore import QCoreApplication, QTimer, Qt, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtWebEngineQuick import QtWebEngineQuick
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings

from .tergi import PRODUCT_SCRIPT, SEARCH_SCRIPT


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("search", "product"):
        return 2
    kind, url = sys.argv[1:]
    if not re.fullmatch(r"https://tergi\.app/(?:catalog\?[^\s]*|product/\d+(?:\?lang=ru)?)", url):
        return 2
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    QtWebEngineQuick.initialize()
    app = QGuiApplication([])
    profile = QWebEngineProfile()  # off-the-record
    page = QWebEnginePage(profile)
    page.settings().setAttribute(QWebEngineSettings.WebAttribute.AutoLoadImages, False)
    attempts = 0
    done = False
    poll = QTimer()
    poll.setInterval(500)

    def read(value):
        nonlocal done
        if done:
            return
        try:
            data = json.loads(value or "{}")
        except (ValueError, TypeError):
            return
        ready = bool(data.get("offers")) if kind == "product" else bool(data.get("products")) or (attempts >= 16 and data.get("ready"))
        if ready:
            done = True
            from .worker_result import emit_result
            emit_result(data)
            poll.stop()
            app.quit()

    def inspect():
        nonlocal attempts
        attempts += 1
        page.runJavaScript(SEARCH_SCRIPT if kind == "search" else PRODUCT_SCRIPT, read)

    def loaded(ok):
        if not ok:
            app.exit(3)
        else:
            poll.start()
            inspect()

    page.loadFinished.connect(loaded)
    poll.timeout.connect(inspect)
    QTimer.singleShot(30000, lambda: app.exit(4))
    page.load(QUrl(url))
    result = app.exec()
    # Destroy the page before its profile.
    del page
    del profile
    return result


if __name__ == "__main__":
    sys.exit(main())
