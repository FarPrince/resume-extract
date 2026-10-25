import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as T
from PySide6.QtCore import Qt, QPoint, QPointF
from PySide6.QtGui import QGuiApplication, QWheelEvent
from PySide6.QtCore import QCoreApplication
from PySide6.QtTest import QTest

app, engine, ctl, win = T.boot()
NO, CT, AL, SH = (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ControlModifier,
                  Qt.KeyboardModifier.AltModifier, Qt.KeyboardModifier.ShiftModifier)
K = Qt.Key
sh = ctl._sheet
fails = []


def check(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + (f"   [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(label)


def where():
    return sh.rows[sh.row]["sectionTitle"], sh.row, sh.col


def clip():
    return QGuiApplication.clipboard().text()


def focus_cls():
    return win.activeFocusItem().metaObject().className()


def to_grid():
    T.key(win, K.Key_Return)


# --- startup
check("search bar focused at startup", focus_cls() == "QQuickTextInput" and ctl.mode == "search")
check("four cells per row at this width", ctl._cols == 4, str(ctl._cols))
first_row = sh.first_cell_row()
check("grid rows wrap (no row wider than 4 cells)", all(len(r["cells"]) <= 4 for r in sh.rows if r["type"] == "cell"))
check("flat sections are not one tall column", len([r for r in sh.rows if r["type"] == "cell" and r["sectionTitle"] == "Personal Info"]) <= 5)

# --- Enter in the search bar moves focus to the first cell
T.key(win, K.Key_Down); T.key(win, K.Key_Right)          # move the cursor away first
T.key(win, K.Key_Return)
check("Enter in search switches to grid mode", ctl.mode == "grid")
check("Enter in search lands on the first cell", (sh.row, sh.col) == (first_row, 0), str(where()))
check("keyboard focus moved off the search bar", focus_cls() != "QQuickTextInput", focus_cls())

# --- arrows in grid mode
T.key(win, K.Key_Right); check("Right moves one cell", sh.col == 1)
T.key(win, K.Key_Down); check("Down moves one row", sh.row == first_row + 1 and sh.col == 1, str(where()))
T.key(win, K.Key_Up); check("Up moves back", sh.row == first_row)
T.key(win, K.Key_Left); check("Left moves back", sh.col == 0)
T.key(win, K.Key_Left); check("Left stops at the row start", sh.col == 0)

# --- Enter copies in grid mode
T.key(win, K.Key_Right)
T.key(win, K.Key_Return)
check("Enter in the grid copies the cell", clip() == sh.current()["text"] and clip() != "", clip())

# --- Ctrl+arrow sections
T.key(win, K.Key_Down, CT); check("Ctrl+Down -> Education", where()[0] == "Education", str(where()))
T.key(win, K.Key_Down, CT); check("Ctrl+Down -> Professional Experiences", where()[0] == "Professional Experiences", str(where()))
T.key(win, K.Key_Up, CT); check("Ctrl+Up -> previous section", where()[0] == "Education", str(where()))
T.key(win, K.Key_Right, CT); check("Ctrl+Right also skips a section", where()[0] == "Professional Experiences", str(where()))

# --- Alt+arrow ends
T.key(win, K.Key_Right, AL); check("Alt+Right -> last cell of the row", sh.col == sh.last_col(), str(where()))
T.key(win, K.Key_Left, AL); check("Alt+Left -> first cell of the row", sh.col == 0)
T.key(win, K.Key_Down, AL); check("Alt+Down -> last row of the sheet", sh.row == sh.last_cell_row() and where()[0] == "Application Questions", str(where()))
T.key(win, K.Key_Up, AL); check("Alt+Up -> first row of the sheet", sh.row == first_row)

# --- column memory down a block
T.key(win, K.Key_Right, AL); T.key(win, K.Key_Down)
check("column kept moving down", sh.col == min(3, sh.last_col()))

# --- typing in the grid starts a search
T.key(win, K.Key_Up, AL)
T.typ(win, "phone")
check("typing in the grid moves to search", ctl.mode == "search" and ctl.searchText == "phone", f"{ctl.mode} {ctl.searchText!r}")
check("search has focus again", focus_cls() == "QQuickTextInput")
check("search lands on the match", sh.current()["label"] == "Phone", str(sh.current()))
T.key(win, K.Key_Return)
check("Enter after searching jumps to the first result cell", ctl.mode == "grid" and sh.current()["label"] == "Phone", str(where()))
T.key(win, K.Key_Return)
check("second Enter copies it", clip() == sh.current()["text"] and clip().startswith("("), clip())

# --- Esc: grid -> search, search -> clear
T.key(win, K.Key_Escape)
check("Esc in the grid goes back to search (text kept)", ctl.mode == "search" and ctl.searchText == "phone")
T.key(win, K.Key_Escape)
check("Esc in search clears it", ctl.searchText == "")
check("cursor stays on the found cell", sh.current()["label"] == "Phone")

# --- search-bar caret keys with text present
T.typ(win, "abc")
col = sh.col
T.key(win, K.Key_Left)
check("Left in search text moves the caret, not the grid", sh.col == col)
T.key(win, K.Key_F, CT)
check("Ctrl+F selects the search text", win.activeFocusItem().property("selectedText") == "abc")
T.key(win, K.Key_Escape)

# --- window activation returns focus to search
to_grid()
check("in grid mode", ctl.mode == "grid")
ctl.windowActivated(); T.pump(80)
check("activating the window refocuses the search bar", ctl.mode == "search" and focus_cls() == "QQuickTextInput")

# --- editing + undo
to_grid()
sh.set_cursor(first_row, 3); ctl._cursor_updated()
old = sh.current()["text"]
T.key(win, K.Key_F2)
check("F2 starts edit", ctl.editing and focus_cls() == "QQuickTextEdit")
T.typ(win, "Brooklyn"); T.key(win, K.Key_Return)
check("Enter commits", (not ctl.editing) and sh.current()["text"] == "Brooklyn", sh.current()["text"])
check("edited cell is marked manual", sh.current()["source"] == "manual")
check("focus returns to the grid after an edit", ctl.mode == "grid" and focus_cls() != "QQuickTextEdit")
T.key(win, K.Key_Z, CT); check("Ctrl+Z undoes", sh.current()["text"] == old)
T.key(win, K.Key_Y, CT); check("Ctrl+Y redoes", sh.current()["text"] == "Brooklyn")
T.key(win, K.Key_R, CT); check("Ctrl+R resets to the resume value", sh.current()["text"] == old)
T.key(win, K.Key_F2); T.typ(win, "zzz"); T.key(win, K.Key_Escape)
check("Esc cancels an edit", (not ctl.editing) and sh.current()["text"] == old)
T.key(win, K.Key_Delete); check("Delete clears the cell", sh.current()["text"] == "")
T.key(win, K.Key_Z, CT); check("undo restores it", sh.current()["text"] == old)

# --- dialogs
T.key(win, K.Key_F1); check("F1 opens shortcuts", ctl.dialog == "shortcuts")
T.key(win, K.Key_Escape); check("Esc closes the dialog", ctl.dialog == "")
check("grid focus restored after the dialog", ctl.mode == "grid" and focus_cls() not in ("QQuickTextInput", "QQuickTextEdit"), focus_cls())
T.key(win, K.Key_Comma, CT); check("Ctrl+, opens settings", ctl.dialog == "settings"); T.key(win, K.Key_Escape)

# --- copy row
sh.set_cursor(sh.section_starts()[2], 0); ctl._cursor_updated()
T.key(win, K.Key_C, CT | SH)
check("Ctrl+Shift+C copies the row, tab-separated", clip().count("\t") >= 3, clip()[:50])

# --- wheel scrolling: desktop "scroll lines" x the user's speed factor; touchpad coasts
def find_list(item):
    if item.metaObject().className().startswith("QQuickListView"):
        return item
    for c in item.childItems():
        r = find_list(c)
        if r:
            return r
lv = find_list(win.contentItem())
T.key(win, K.Key_Up, AL); T.pump(200)
speed = ctl.scrollSpeed
lines = QGuiApplication.styleHints().wheelScrollLines()
y0 = lv.property("contentY")
ev = QWheelEvent(QPointF(600, 400), QPointF(600, 400), QPoint(0, 0), QPoint(0, -120),
                 Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
QCoreApplication.sendEvent(win, ev); T.pump(400)
y1 = lv.property("contentY")
check("a wheel notch scrolls scrollLines*20*speed px", abs((y1 - y0) - lines * 20 * speed) < 2, f"{y0}->{y1}, lines={lines}, speed={speed}")
check("default notch is at least ~100px (not sluggish)", (y1 - y0) >= 100, str(y1 - y0))

ctl.setScrollSpeed(4.0); T.pump(50)
y2 = lv.property("contentY")
QCoreApplication.sendEvent(win, QWheelEvent(QPointF(600, 400), QPointF(600, 400), QPoint(0, 0), QPoint(0, -120),
                 Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)); T.pump(400)
check("the speed setting scales scrolling", abs((lv.property("contentY") - y2) - lines * 20 * 4.0) < 2, str(lv.property("contentY") - y2))
ctl.setScrollSpeed(2.0)

# touchpad: swipe, then lift (start from the top so there is room to coast)
lv.setProperty("contentY", 0.0); T.pump(100)
y3 = lv.property("contentY")
for _ in range(12):
    QCoreApplication.sendEvent(win, QWheelEvent(QPointF(600, 400), QPointF(600, 400), QPoint(0, -30), QPoint(0, 0),
        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.ScrollUpdate, False))
    T.pump(12)
y_lift = lv.property("contentY")
check("touchpad scrolls with the fingers (delta x speed)", y_lift - y3 >= 12 * 30 * 2 * 0.9, f"{y3}->{y_lift}")
T.pump(900)
y_end = lv.property("contentY")
check("touchpad swipe coasts after lift-off", y_end > y_lift + 40, f"{y_lift}->{y_end}")
prev, settled = None, False
for _ in range(25):                       # coasting ends on its own within a few seconds
    T.pump(200)
    cur = lv.property("contentY")
    if cur == prev:
        settled = True
        break
    prev = cur
check("coasting comes to rest", settled)
check("content never scrolls sideways", lv.property("contentX") == 0 and lv.property("contentWidth") <= lv.property("width") + 1)

# the speed setting persists
ctl.setScrollSpeed(3.5)
from PySide6.QtCore import QSettings
saved = QSettings(os.path.join(os.path.dirname(ctl.dataPath), "settings.ini"), QSettings.Format.IniFormat)
check("scroll speed is saved", float(saved.value("scrollSpeed")) == 3.5)

print()
print("FAILURES:", fails if fails else "none")
