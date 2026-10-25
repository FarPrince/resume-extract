#!/usr/bin/env python3
"""Resume Copier: a native Qt Quick (Material 3 Expressive) spreadsheet for
copying resume fields into job application forms."""
import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)

from PySide6.QtCore import QCoreApplication, QEvent, QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

from controller import Controller  # noqa: E402


def load_icon():
    """App icon: the installed theme icon, else the bundled hicolor tree (source checkout)."""
    icon = QIcon.fromTheme("resume-copier")
    if not icon.isNull():
        return icon
    icon = QIcon()
    root = os.path.join(APP_DIR, "..", "packaging", "icons", "hicolor")
    if os.path.isdir(root):
        for size in sorted(os.listdir(root)):
            png = os.path.join(root, size, "apps", "resume-copier.png")
            if os.path.exists(png):
                icon.addFile(png)
    return icon


def _teardown(engine):
    """Destroy the QML window and engine while the controller is still alive, so no
    binding ever evaluates `ctl` after the controller is gone (otherwise exit logs a
    flood of "Cannot read property ... of null")."""
    for obj in engine.rootObjects():
        obj.deleteLater()
    engine.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def create_app(argv, data_path=None, resume_path=None, references_path=None):
    argv = list(argv)
    theme = os.environ.get("RESUME_COPIER_THEME", "")
    if theme in ("dark", "light"):      # picked up by qml/Theme.qml
        argv.append(f"--theme={theme}")
    app = QGuiApplication(argv)
    app.setApplicationName("resume-copier")
    app.setApplicationDisplayName("Resume Copier")
    app.setDesktopFileName("resume-copier")   # matches resume-copier.desktop (Wayland app id)

    app.setWindowIcon(load_icon())

    controller = Controller(data_path, resume_path, references_path)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("ctl", controller)
    engine.load(QUrl.fromLocalFile(os.path.join(APP_DIR, "qml", "Main.qml")))
    if not engine.rootObjects():
        raise SystemExit("Failed to load the QML interface")
    app.aboutToQuit.connect(lambda: _teardown(engine))
    return app, engine, controller


def main():
    app, engine, controller = create_app(sys.argv)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
