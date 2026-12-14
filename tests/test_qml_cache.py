"""Regression: an upgrade must not keep running the previous release's QML.

Packaged files can share one timestamp across releases; Qt's compiled-QML cache is keyed
by path + mtime, so it served stale UI. This reproduces that and checks main.py avoids it.

Whether plain Qt serves the stale copy depends on the Qt version (6.12 recompiles when the
content changes), so that part is only reported. What must always hold is that the app's
entry point shows the new UI and neither reads nor writes the compiled-QML cache."""
import glob
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")
MARK = "Updating from a new resume"
FIXED_MTIME = 1_700_000_000
fails = []

CHILD = r'''
import os, sys
sys.path.insert(0, sys.argv[1])
mode = sys.argv[2]
from PySide6.QtCore import QUrl
if mode == "raw":     # plain Qt bootstrap, no main.py: shows what the cache does by default
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterSingletonInstance
    from controller import Controller
    from palette import AccentScheme
    app = QGuiApplication(["x"])
    accent = AccentScheme(app)
    qmlRegisterSingletonInstance(AccentScheme, "ResumeCopier.Accent", 1, 0, "Accent", accent)
    ctl = Controller(os.path.join(sys.argv[3], "data.json"))
    engine = QQmlApplicationEngine(); engine.rootContext().setContextProperty("ctl", ctl)
    engine.load(QUrl.fromLocalFile(os.path.join(sys.argv[1], "qml", "Main.qml")))
else:                 # the real entry point
    import main as M
    app, engine, ctl = M.create_app(["x"], data_path=os.path.join(sys.argv[3], "data.json"))
def texts(item):
    t = item.property("text")
    if isinstance(t, str): yield t
    for c in item.childItems(): yield from texts(c)
import shiboken6
from PySide6.QtQuick import QQuickWindow
win = shiboken6.wrapInstance(shiboken6.getCppPointer(engine.rootObjects()[0])[0], QQuickWindow)
found = any(MARK in t for t in texts(win.contentItem()))
print("FOUND" if found else "MISSING")
'''.replace("MARK", repr(MARK))


def check(label, cond):
    print(("PASS " if cond else "FAIL ") + label)
    if not cond:
        fails.append(label)


def run(mode, app_dir, tmp):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
               XDG_CACHE_HOME=os.path.join(tmp, "cache"))
    env.pop("QML_DISABLE_DISK_CACHE", None)
    r = subprocess.run([sys.executable, "-I", "-c", CHILD, app_dir, mode, tmp], env=env, capture_output=True, text=True)
    return r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "ERROR " + r.stderr[-300:]


def stamp(app_dir):
    for root, _, files in os.walk(os.path.join(app_dir, "qml")):
        for f in files:
            os.utime(os.path.join(root, f), (FIXED_MTIME, FIXED_MTIME))


tmp = tempfile.mkdtemp(prefix="rc-cache-")
app_dir = os.path.join(tmp, "app")
shutil.copytree(SRC, app_dir, ignore=shutil.ignore_patterns("__pycache__"))
dialogs = os.path.join(app_dir, "qml", "Dialogs.qml")
new_text = open(dialogs).read()

# "previous release": same file with the section text changed, stamped with the shared mtime
open(dialogs, "w").write(new_text.replace(MARK, "OLD RELEASE TEXT"))
stamp(app_dir)
check("previous release shows its own UI (and primes the cache)", run("raw", app_dir, tmp) == "MISSING")

# "upgrade": new file content, identical mtime, same path
open(dialogs, "w").write(new_text)
stamp(app_dir)
stale = run("raw", app_dir, tmp)
check("plain Qt still loads the upgraded file", stale in ("MISSING", "FOUND"))
print("NOTE this Qt " + ("serves the stale cached UI" if stale == "MISSING" else "recompiled despite the same mtime"))
check("the app's entry point shows the upgraded UI despite the old cache", run("app", app_dir, tmp) == "FOUND")


def compiled():
    return glob.glob(os.path.join(tmp, "cache", "**", "*.qmlc"), recursive=True)


check("plain Qt writes a QML cache here (so the next check means something)", compiled())
shutil.rmtree(os.path.join(tmp, "cache"))
run("app", app_dir, tmp)
check("the app's entry point writes no QML cache", not compiled())

print("\nFAILURES:", fails if fails else "none")
