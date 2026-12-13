"""Run with python main.py; paths are independent of the working directory."""
import sys
from pathlib import Path

# A packaged application also hosts the isolated catalog workers. Dispatch before
# importing/creating the main GUI so a price lookup never opens another window.
if len(sys.argv) >= 3 and sys.argv[1] == "--wtc-worker":
    worker = sys.argv[2]
    sys.argv = [sys.argv[0]] + sys.argv[3:]
    if worker == "tergi":
        from app.tergi_worker import main as worker_main
    elif worker == "noste":
        from app.noste_worker import main as worker_main
    elif worker == "yarmarka":
        from app.yarmarka_worker import main as worker_main
    else:
        sys.exit(2)
    sys.exit(worker_main())

from PySide6.QtCore import QCoreApplication, QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from app.backend import Backend


def main():
    project_dir = Path(__file__).resolve().parent
    if sys.platform == "win32":
        # Give the Qt application its own taskbar identity when launched via Python.
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("WTC.Desktop")
    # Keep the existing settings namespace so saved recipes and menus remain available.
    QCoreApplication.setOrganizationName("WeekPlate")
    QCoreApplication.setApplicationName("WeekPlate")
    QCoreApplication.setApplicationVersion("1.0.0")
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication(sys.argv)
    app.setApplicationDisplayName("WTC")
    app.setWindowIcon(QIcon(str(project_dir / "assets" / "branding" / "wtc.ico")))
    engine = QQmlApplicationEngine()
    backend = Backend()
    engine.setInitialProperties({"backend": backend})
    engine.load(QUrl.fromLocalFile(str(project_dir / "qml" / "Main.qml")))
    if not engine.rootObjects():
        return 1
    # Useful for CI / smoke runs without a display. Never alters user preferences.
    if "--smoke-test" in sys.argv:
        QTimer.singleShot(800, app.quit)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
