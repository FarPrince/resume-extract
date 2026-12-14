import sys, shutil, os, json
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as T
T.realdocs.require()
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
K = Qt.Key; CT = Qt.KeyboardModifier.ControlModifier; SH = Qt.KeyboardModifier.ShiftModifier
fails = []
def check(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + (f"   [{extra}]" if extra and not cond else ""))
    if not cond: fails.append(label)

app, engine, ctl, win = T.boot()
sh = ctl._sheet
def focus_cls(): return win.activeFocusItem().metaObject().className()
def goto_section(title):
    for i, r in enumerate(sh.rows):
        if r["type"] == "cell" and r["sectionTitle"] == title:
            sh.set_cursor(i, 0); ctl._cursor_updated(); T.pump(60); return
    raise SystemExit("no section " + title)

# --- add a table row with Ctrl+N, type into it, commit
goto_section("References")
n_before = len([r for r in sh.rows if r["type"]=="entry" and r["sectionId"]=="references"])
T.key(win, K.Key_N, CT)
check("Ctrl+N adds a row and starts editing", ctl.editing)
T.typ(win, "Alex Example"); T.key(win, K.Key_Tab)
check("Tab commits and moves right", (not ctl.editing) and sh.col == 1, f"col={sh.col} editing={ctl.editing}")
check("new row exists", len([r for r in sh.rows if r["type"]=="entry" and r["sectionId"]=="references"]) == n_before + 1)
check("name saved in the new entry", any(c["text"] == "Alex Example" for r in sh.rows if r["type"]=="cell" for c in r["cells"]))
T.key(win, K.Key_F2); T.typ(win, "alex@example.com"); T.key(win, K.Key_Return)
check("typing into a blank table cell fills it", sh.current()["text"] == "alex@example.com", sh.current()["text"])
# --- delete row
T.key(win, K.Key_Backspace, CT | SH)
check("Ctrl+Shift+Backspace deletes the entry", len([r for r in sh.rows if r["type"]=="entry" and r["sectionId"]=="references"]) == n_before)
T.key(win, K.Key_Z, CT)
check("undo brings the row back", len([r for r in sh.rows if r["type"]=="entry" and r["sectionId"]=="references"]) == n_before + 1)

# --- entry in a table survives a re-extract (manual row kept)
ctl.reextract("references", ctl._data["referencesPath"]); T.pump(100)
check("manual row survives re-extract", any(r["type"]=="cell" and r["cells"][0]["text"]=="Alex Example" for r in sh.rows))

# --- add a field to a list section via prompt
goto_section("Application Questions")
T.key(win, K.Key_N, CT)
check("Ctrl+N on a list opens the field prompt", ctl.dialog == "prompt")
check("prompt input focused", focus_cls() == "QQuickTextInput" and win.activeFocusItem().property("text") == "")
T.typ(win, "Security Clearance"); T.key(win, K.Key_Return); T.pump(100)
check("prompt closes and field editor opens", ctl.dialog == "" and ctl.editing, f"dialog={ctl.dialog} editing={ctl.editing}")
T.typ(win, "None"); T.key(win, K.Key_Return)
check("new field has the value", sh.current()["text"] == "None" and sh.current()["label"] == "Security Clearance", str(sh.current()))

# --- add a field to an entry
goto_section("Education")
T.key(win, K.Key_A, CT | SH)
check("Ctrl+Shift+A opens the field prompt", ctl.dialog == "prompt" and ctl.promptTitle == "New field")
T.typ(win, "Honors"); T.key(win, K.Key_Return); T.pump(100)
check("field appears in the entry and opens for editing", ctl.editing and sh.current()["label"] == "Honors", str(sh.current()))
T.typ(win, "Magna"); T.key(win, K.Key_Return)
check("new field keeps its value", sh.current()["text"] == "Magna")

# --- add a section
T.key(win, K.Key_N, CT | SH)
check("Ctrl+Shift+N opens the section prompt", ctl.dialog == "prompt" and ctl.promptToggle != "")
T.typ(win, "Certifications"); T.key(win, K.Key_Return); T.pump(100)
check("section created", any(r["type"]=="section" and r["title"]=="Certifications" for r in sh.rows))
T.key(win, K.Key_Escape)

# --- delete field
goto_section("Application Questions")
before = sum(len(r["cells"]) for r in sh.rows if r["type"]=="cell" and r["sectionTitle"]=="Application Questions")
T.key(win, K.Key_Delete, CT | SH)
check("Ctrl+Shift+Delete deletes the field", sum(len(r["cells"]) for r in sh.rows if r["type"]=="cell" and r["sectionTitle"]=="Application Questions") == before - 1)

# --- search with no matches
T.typ(win, "zzzzqq"); T.pump(150)
check("no matches -> empty sheet", ctl.model.rowCount() == 0 and ctl.statusText == "No matches", ctl.statusText)
T.key(win, K.Key_Return)
check("Enter with no match does nothing (no crash)", True)
print(T.shot(win, "nomatch.png"))
T.key(win, K.Key_Escape)
check("Esc restores the sheet", ctl.model.rowCount() > 30)

# --- search then Alt+Down stays inside results
T.typ(win, "intern"); T.key(win, K.Key_Down, T.Qt.KeyboardModifier.AltModifier)
check("Alt+Down inside results lands on last match row", sh.rows[sh.row]["sectionTitle"] in ("Professional Experiences",), sh.rows[sh.row]["sectionTitle"])
T.key(win, K.Key_Escape)

# --- section search shows entire section
T.typ(win, "references"); T.pump(100)
check("matching a section title shows the whole section", sum(1 for r in sh.rows if r["type"]=="cell") >= 9)
T.key(win, K.Key_Escape)

# --- persistence: new app instance loads the saved data
data = json.load(open(ctl.dataPath))
check("changes persisted to data.json", any(g["label"]=="Certifications" for g in data["groups"]))
check("schema version stamped", data.get("schemaVersion") == 2)

# --- edge: empty/short states
T.key(win, K.Key_Home, CT); T.key(win, K.Key_End, CT)
check("Ctrl+Home / Ctrl+End work", sh.row == sh.last_cell_row())

print("\nFAILURES:", fails if fails else "none")
