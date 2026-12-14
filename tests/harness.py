"""Offscreen test harness: boots the real app on Qt's offscreen platform
(nothing is shown on screen) with a throwaway data file, and drives it with
real key events. Run tests with:  python3 -I tests/test_keys.py"""
import os
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "src"))

import realdocs  # noqa: E402  (sets the document env vars before the app is imported)

import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtQuick import QQuickWindow
from PySide6.QtTest import QTest

import main as M

SCRATCH = tempfile.mkdtemp(prefix="resume-copier-test-")


def boot(theme=None, width=1320, height=820):
    if theme:
        os.environ["RESUME_COPIER_THEME"] = theme
    app, engine, ctl = M.create_app(
        ["resume-copier"], data_path=os.path.join(tempfile.mkdtemp(dir=SCRATCH), "data.json"))
    raw = engine.rootObjects()[0]
    win = shiboken6.wrapInstance(shiboken6.getCppPointer(raw)[0], QQuickWindow)
    win.resize(width, height)
    win.show()
    win.requestActivate()
    pump(300)
    return app, engine, ctl, win


def pump(ms=150):
    QTest.qWait(ms)


def key(win, k, mods=Qt.KeyboardModifier.NoModifier):
    QTest.keyClick(win, k, mods)
    pump(60)


def typ(win, text):
    for ch in text:
        QTest.keyClick(win, ch, Qt.KeyboardModifier.NoModifier)
    pump(80)


def shot(win, name):
    path = os.path.join(SCRATCH, name)
    win.grabWindow().save(path)
    return path
