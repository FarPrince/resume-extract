#!/usr/bin/env python3
"""Resume Copier: a native Qt Quick (Material 3 Expressive) spreadsheet for
copying resume fields into job application forms."""
import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)

# Never trust Qt's compiled-QML cache: it is keyed by file path + mtime, and packaged
# files can carry identical timestamps across releases, which made upgrades keep
# running the previous release's QML. The UI is tiny, so compiling at startup is free.
os.environ.setdefault("QML_DISABLE_DISK_CACHE", "1")

from PySide6.QtCore import QCoreApplication, QEvent, QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterSingletonInstance  # noqa: E402

from controller import Controller  # noqa: E402
from palette import AccentScheme  # noqa: E402


APP_ID = "io.github.farprince.ResumeCopier"   # desktop file, icon and Wayland app id share this name


def load_icon():
    """App icon: the installed theme icon (KDE recolors it with the accent color),
    else the bundled SVG when running from a source checkout."""
    icon = QIcon.fromTheme(APP_ID)
    if not icon.isNull():
        return icon
    svg = os.path.join(APP_DIR, "..", "packaging", "icons", "hicolor", "scalable", "apps", APP_ID + ".svg")
    return QIcon(svg) if os.path.exists(svg) else QIcon()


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
    app.setDesktopFileName(APP_ID)   # Wayland app id -> APP_ID.desktop -> taskbar icon

    app.setWindowIcon(load_icon())

    # Material colors come from the desktop accent (Theme.qml reads them as `Accent`).
    app._accent = AccentScheme(app)
    qmlRegisterSingletonInstance(AccentScheme, "ResumeCopier.Accent", 1, 0, "Accent", app._accent)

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
