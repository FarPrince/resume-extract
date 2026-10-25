"""Qt glue: exposes the spreadsheet to QML. All behavior (navigation, edits,
undo, clipboard, focus modes) lives here or in sheet.py/store.py; QML only draws."""
import copy
import os
import shutil
import sys

from PySide6.QtCore import (
    QAbstractListModel, QFileSystemWatcher, QModelIndex, QObject, Property, QSettings, Qt,
    QTimer, Signal, Slot,
)
from PySide6.QtGui import QGuiApplication

import sheet as H
import store as S

DEFAULT_RESUME_PATH = os.environ.get(
    "RESUME_COPIER_RESUME", "/path/to/Applications/Resume.docx")
DEFAULT_REFERENCES_PATH = os.environ.get(
    "RESUME_COPIER_REFERENCES", "/path/to/Applications/References.docx")

SCHEMA_VERSION = 2
UNDO_LIMIT = 100

ROLE_DEFAULTS = {
    "type": "", "sectionId": "", "title": "", "count": 0, "repeatable": False,
    "canDelete": False, "addLabel": "", "cells": [], "roundTop": False, "roundBottom": False,
    "rowNumber": 0, "text": "", "entryLabel": "",
}
ROLE_KEYS = list(ROLE_DEFAULTS)

CTRL = Qt.KeyboardModifier.ControlModifier.value
ALT = Qt.KeyboardModifier.AltModifier.value
SHIFT = Qt.KeyboardModifier.ShiftModifier.value
META = Qt.KeyboardModifier.MetaModifier.value
K = Qt.Key


class SheetModel(QAbstractListModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = []
        self._roles = {Qt.ItemDataRole.UserRole + 1 + i: k.encode() for i, k in enumerate(ROLE_KEYS)}

    def roleNames(self):
        return self._roles

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role):
        if not index.isValid() or not (0 <= index.row() < len(self._rows)):
            return None
        key = self._roles.get(role)
        if not key:
            return None
        name = key.decode()
        return self._rows[index.row()].get(name, ROLE_DEFAULTS[name])

    def set_rows(self, rows):
        self.beginResetModel()
        self._rows = rows
        self.endResetModel()


class Controller(QObject):
    cursorChanged = Signal()
    searchTextChanged = Signal()
    editingChanged = Signal()
    toastChanged = Signal()
    flashChanged = Signal()
    statusChanged = Signal()
    dialogChanged = Signal()
    promptChanged = Signal()
    settingsChanged = Signal()
    undoStateChanged = Signal()
    modeChanged = Signal()
    focusRequested = Signal(bool)        # focus the widget for the current mode; arg: select all text
    typeIntoSearch = Signal(str)         # printable key pressed in grid mode: append to the search box
    scrollToCursor = Signal()
    scrollSpeedChanged = Signal()

    def __init__(self, data_path=None, resume_path=None, references_path=None, parent=None):
        super().__init__(parent)
        self._data_path = data_path or S.default_data_path()
        self._sheet = H.Sheet()
        self._model = SheetModel(self)
        self._cols = 4
        self._mode = "search"            # "search" or "grid": which one holds keyboard focus
        self._search = ""
        self._editing = False
        self._edit_text = ""
        self._toast = ""
        self._toast_seq = 0
        self._flash = (-1, -1, 0)
        self._dialog = ""
        self._prompt = {"kind": "", "title": "", "label": "", "toggle": "", "target": ""}
        self._warnings = ""
        self._undo = []
        self._redo = []
        self._saved_sig = None
        self._settings = QSettings(os.path.join(os.path.dirname(self._data_path), "settings.ini"),
                                   QSettings.Format.IniFormat)
        try:
            self._scroll_speed = max(0.5, min(5.0, float(self._settings.value("scrollSpeed", 2.0))))
        except (TypeError, ValueError):
            self._scroll_speed = 2.0
        self._load(resume_path or DEFAULT_RESUME_PATH, references_path or DEFAULT_REFERENCES_PATH)
        self._rebuild(first=True)

        # Pick up changes made outside the app (e.g. the update CLI).
        self._watcher = QFileSystemWatcher(self)
        os.makedirs(os.path.dirname(self._data_path), exist_ok=True)
        self._watcher.addPath(os.path.dirname(self._data_path))
        if os.path.exists(self._data_path):
            self._watcher.addPath(self._data_path)
        self._watch_timer = QTimer(self)
        self._watch_timer.setSingleShot(True)
        self._watch_timer.setInterval(200)
        self._watch_timer.timeout.connect(self._check_external)
        self._watcher.directoryChanged.connect(lambda _p: self._watch_timer.start())
        self._watcher.fileChanged.connect(lambda _p: self._watch_timer.start())

    # ------------------------------------------------------------ loading / saving
    def _file_sig(self):
        try:
            st = os.stat(self._data_path)
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return None

    def _load(self, resume_path, references_path):
        data = S.load(self._data_path)
        if data is None:
            data, warnings = S.build_initial_data(resume_path, references_path)
            data["schemaVersion"] = SCHEMA_VERSION
            self._warnings = "\n".join(warnings)
            self._data = data
            self._save()
            return
        if data.get("schemaVersion", 1) < SCHEMA_VERSION:
            path = data.get("resumePath")
            if path and os.path.isfile(path):
                S.reextract(data, "resume", path)
            data["schemaVersion"] = SCHEMA_VERSION
            self._data = data
            self._save()
            return
        self._data = data
        self._saved_sig = self._file_sig()

    def _save(self):
        S.save(self._data_path, self._data)
        self._saved_sig = self._file_sig()

    def _check_external(self):
        sig = self._file_sig()
        if sig is None or sig == self._saved_sig:
            return
        try:
            new = S.load(self._data_path)
        except Exception:
            return
        if not new or "groups" not in new:
            return
        self._saved_sig = sig
        if self._data_path not in self._watcher.files() and os.path.exists(self._data_path):
            self._watcher.addPath(self._data_path)
        self._undo.append(copy.deepcopy(self._data))
        del self._undo[:-UNDO_LIMIT]
        self._redo.clear()
        self._data = new
        self.undoStateChanged.emit()
        self.settingsChanged.emit()
        self._rebuild()
        self._show_toast("Updated from outside the app (Ctrl+Z to undo)")

    # ------------------------------------------------------------ rebuild
    def _rebuild(self, first=False, ident=None, fallback=0):
        if ident is None and not first:
            ident = self._sheet.identity()
            fallback = self._sheet.row
        rows = H.build_rows(self._data, self._search, self._cols)
        self._sheet.set_rows(rows)
        if ident is not None:
            self._sheet.restore(ident, fallback)
        self._model.set_rows(rows)
        self._cursor_updated()

    def _cursor_updated(self):
        self.cursorChanged.emit()
        self.statusChanged.emit()
        self.scrollToCursor.emit()

    @Slot(int)
    def setColumns(self, n):
        n = max(1, min(8, int(n)))
        if n != self._cols:
            self._cols = n
            self._rebuild()

    # ------------------------------------------------------------ mutation w/ undo
    def _mutate(self, fn, toast=None, ident=None):
        if ident is None:
            ident = self._sheet.identity()
        fallback = self._sheet.row
        snapshot = copy.deepcopy(self._data)
        try:
            fn()
        except Exception as e:  # surface, don't crash the UI
            self._data = snapshot
            self._show_toast(f"Error: {e}")
            return False
        self._undo.append(snapshot)
        del self._undo[:-UNDO_LIMIT]
        self._redo.clear()
        self._save()
        self.undoStateChanged.emit()
        self._rebuild(ident=ident, fallback=fallback)
        if toast:
            self._show_toast(toast)
        return True

    def _show_toast(self, text):
        self._toast = text
        self._toast_seq += 1
        self.toastChanged.emit()

    @Slot()
    def undo(self):
        if not self._undo:
            self._show_toast("Nothing to undo")
            return
        self._redo.append(copy.deepcopy(self._data))
        self._data = self._undo.pop()
        self._save()
        self.undoStateChanged.emit()
        self._rebuild()
        self._show_toast("Undone")

    @Slot()
    def redo(self):
        if not self._redo:
            self._show_toast("Nothing to redo")
            return
        self._undo.append(copy.deepcopy(self._data))
        self._data = self._redo.pop()
        self._save()
        self.undoStateChanged.emit()
        self._rebuild()
        self._show_toast("Redone")

    # ------------------------------------------------------------ focus mode
    def _set_mode(self, mode):
        if mode != self._mode:
            self._mode = mode
            self.modeChanged.emit()

    @Slot(str)
    def setMode(self, mode):
        """Called by QML when keyboard focus actually moves (e.g. a mouse click)."""
        if mode in ("search", "grid"):
            self._set_mode(mode)

    @Slot()
    def windowActivated(self):
        """The search bar takes focus whenever the window gains focus."""
        if self._dialog or self._editing:
            return
        self._set_mode("search")
        self.focusRequested.emit(False)

    def _refocus(self, select_all=False):
        self.focusRequested.emit(select_all)

    # ------------------------------------------------------------ properties
    def _get_model(self):
        return self._model
    model = Property(QObject, _get_model, constant=True)

    def _get_mode(self):
        return self._mode
    mode = Property(str, _get_mode, notify=modeChanged)

    def _get_search(self):
        return self._search
    searchText = Property(str, _get_search, notify=searchTextChanged)

    def _get_editing(self):
        return self._editing
    editing = Property(bool, _get_editing, notify=editingChanged)

    def _get_edit_text(self):
        return self._edit_text
    editText = Property(str, _get_edit_text, notify=editingChanged)

    def _get_row(self):
        return self._sheet.row
    curRow = Property(int, _get_row, notify=cursorChanged)

    def _get_col(self):
        return self._sheet.col
    curCol = Property(int, _get_col, notify=cursorChanged)

    def _get_toast(self):
        return self._toast
    toastText = Property(str, _get_toast, notify=toastChanged)

    def _get_toast_seq(self):
        return self._toast_seq
    toastSeq = Property(int, _get_toast_seq, notify=toastChanged)

    def _get_flash_row(self):
        return self._flash[0]
    flashRow = Property(int, _get_flash_row, notify=flashChanged)

    def _get_flash_col(self):
        return self._flash[1]
    flashCol = Property(int, _get_flash_col, notify=flashChanged)

    def _get_flash_seq(self):
        return self._flash[2]
    flashSeq = Property(int, _get_flash_seq, notify=flashChanged)

    def _get_dialog(self):
        return self._dialog
    dialog = Property(str, _get_dialog, notify=dialogChanged)

    def _get_prompt_title(self):
        return self._prompt["title"]
    promptTitle = Property(str, _get_prompt_title, notify=promptChanged)

    def _get_prompt_label(self):
        return self._prompt["label"]
    promptLabel = Property(str, _get_prompt_label, notify=promptChanged)

    def _get_prompt_toggle(self):
        return self._prompt["toggle"]
    promptToggle = Property(str, _get_prompt_toggle, notify=promptChanged)

    def _get_resume_path(self):
        return self._data.get("resumePath", "")
    resumePath = Property(str, _get_resume_path, notify=settingsChanged)

    def _get_refs_path(self):
        return self._data.get("referencesPath", "")
    referencesPath = Property(str, _get_refs_path, notify=settingsChanged)

    def _get_warnings(self):
        return self._warnings
    warnings = Property(str, _get_warnings, notify=settingsChanged)

    def _get_scroll_speed(self):
        return self._scroll_speed
    scrollSpeed = Property(float, _get_scroll_speed, notify=scrollSpeedChanged)

    @Slot(float)
    def setScrollSpeed(self, v):
        v = max(0.5, min(5.0, round(float(v), 1)))
        if v != self._scroll_speed:
            self._scroll_speed = v
            self._settings.setValue("scrollSpeed", v)
            self._settings.sync()
            self.scrollSpeedChanged.emit()

    def _cli_command(self):
        exe = shutil.which("resume-copier-update")
        return exe or f'python3 "{os.path.join(os.path.dirname(os.path.abspath(__file__)), "cli.py")}"'

    def _get_update_prompt(self):
        cli = self._cli_command()
        return (
            "Update my Resume Copier data from my new documents. "
            "My updated resume is at <PATH TO NEW RESUME> and my updated references are at "
            "<PATH TO NEW REFERENCES> (replace these; skip whichever didn't change).\n\n"
            "Use the update-resume skill if you have it. Otherwise run "
            f"`{cli} update --resume <resume> --references <references>` "
            f"(data file: {self._data_path}). It keeps my manual edits and deletions. "
            "Then show me what was added, removed and changed, and flag anything surprising. "
            "If I also gave you details that aren't in a .docx (LinkedIn URL, salary, address...), "
            f"set them with `{cli} set --section <section> --label <label> --value <value>`. "
            "Never edit the data file by hand and never modify my source documents."
        )
    updatePrompt = Property(str, _get_update_prompt, constant=True)

    @Slot()
    def copyUpdatePrompt(self):
        QGuiApplication.clipboard().setText(self._get_update_prompt())
        self._show_toast("Copied the update prompt. Paste it into Claude Code")

    def _get_data_path(self):
        return self._data_path
    dataPath = Property(str, _get_data_path, constant=True)

    def _get_status(self):
        c = self._sheet.current()
        if c is None:
            return "No cell selected" if not self._search else "No matches"
        row = self._sheet.rows[self._sheet.row]
        if row["repeatable"]:
            where = f"{row['sectionTitle']} › {row['entryLabel']} › {c['label']}"
        else:
            where = f"{row['sectionTitle']} › {c['label']}"
        src = {"resume": "from resume", "references": "from references",
               "manual": "edited", "template": "blank template"}.get(c["source"], "")
        return f"{where}  ·  {src}" if src else where
    statusText = Property(str, _get_status, notify=statusChanged)

    def _get_can_undo(self):
        return bool(self._undo)
    canUndo = Property(bool, _get_can_undo, notify=undoStateChanged)

    def _get_can_redo(self):
        return bool(self._redo)
    canRedo = Property(bool, _get_can_redo, notify=undoStateChanged)

    # ------------------------------------------------------------ search
    @Slot(str)
    def setSearch(self, text):
        if text == self._search:
            return
        self._search = text
        self.searchTextChanged.emit()
        ident = self._sheet.identity()
        fallback = self._sheet.row
        rows = H.build_rows(self._data, text, self._cols)
        self._sheet.set_rows(rows)
        if text.strip():
            r, c = self._sheet.first_match()
            if r >= 0:
                self._sheet.set_cursor(r, c)
        elif ident is not None:
            self._sheet.restore(ident, fallback)
        self._model.set_rows(rows)
        self._cursor_updated()

    # ------------------------------------------------------------ cursor / mouse
    @Slot(int, int)
    def selectCell(self, row, col):
        if self._sheet.set_cursor(row, col):
            self._set_mode("grid")
            self._cursor_updated()

    @Slot(int, int)
    def copyCell(self, row, col):
        self.selectCell(row, col)
        self.copyCurrent()

    @Slot(result=int)
    def revealIndex(self):
        """Row to bring into view with the cursor: the headers above the first data row."""
        i = self._sheet.row
        while i > 0 and self._sheet.rows[i - 1]["type"] in ("entry", "section"):
            i -= 1
        return i

    # ------------------------------------------------------------ clipboard
    @Slot()
    def copyCurrent(self):
        c = self._sheet.current()
        if c is None:
            return
        if not c["text"]:
            self._show_toast("Nothing to copy: cell is empty")
            return
        QGuiApplication.clipboard().setText(c["text"])
        self._flash_now()
        self._show_toast(f"Copied {c['label']}")

    @Slot()
    def copyRow(self):
        if not self._sheet.is_cell(self._sheet.row):
            return
        row = self._sheet.rows[self._sheet.row]
        QGuiApplication.clipboard().setText("\t".join(c["text"] for c in row["cells"]))
        self._flash_now()
        self._show_toast("Copied row (tab-separated)")

    def _flash_now(self):
        self._flash = (self._sheet.row, self._sheet.col, self._flash[2] + 1)
        self.flashChanged.emit()

    # ------------------------------------------------------------ editing
    @Slot()
    def startEdit(self):
        c = self._sheet.current()
        if c is None or not c["editable"]:
            self._show_toast("This cell can't be edited")
            return
        self._edit_text = c["text"]
        self._editing = True
        self.editingChanged.emit()

    @Slot()
    def cancelEdit(self):
        if self._editing:
            self._editing = False
            self.editingChanged.emit()
            self._refocus()

    @Slot(str)
    def commitEdit(self, text):
        if not self._editing:
            return
        self._editing = False
        self.editingChanged.emit()
        self._refocus()
        c = self._sheet.current()
        if c is None or text == c["text"]:
            return
        self._mutate(lambda: S.patch_field(self._data, c["fieldId"], value=text), "Updated")

    @Slot(str)
    def commitEditAndMove(self, text):
        self.commitEdit(text)
        self._tab(1)

    @Slot()
    def clearValue(self):
        c = self._sheet.current()
        if c is None or c["text"] == "":
            return
        self._mutate(lambda: S.patch_field(self._data, c["fieldId"], value=""), "Cleared")

    @Slot()
    def deleteField(self):
        c = self._sheet.current()
        if c is None:
            self._show_toast("No field to delete here")
            return
        self._mutate(lambda: S.delete_field(self._data, c["fieldId"]), "Field deleted (Ctrl+Z to undo)")

    @Slot()
    def deleteRow(self):
        """Deletes the whole entry in repeating sections, otherwise just the field."""
        if not self._sheet.is_cell(self._sheet.row):
            return
        row = self._sheet.rows[self._sheet.row]
        if not row["repeatable"]:
            self.deleteField()
            return
        eid = row["entryId"]
        self._mutate(lambda: S.delete_entry(self._data, eid), "Entry deleted (Ctrl+Z to undo)")

    @Slot()
    def resetField(self):
        c = self._sheet.current()
        _, _, f = S.find_field(self._data, c["fieldId"]) if c else (None, None, None)
        if f is None or f.get("resumeValue") is None or f.get("source") in ("resume", "references"):
            self._show_toast("Nothing to reset")
            return
        self._mutate(lambda: S.reset_field(self._data, c["fieldId"]), "Reset to original value")

    # ------------------------------------------------------------ add
    @Slot()
    def addItem(self):
        if self._sheet.is_cell(self._sheet.row):
            self.addToSection(self._sheet.rows[self._sheet.row]["sectionId"])

    @Slot(str)
    def addToSection(self, section_id):
        g = S.find_group(self._data, section_id)
        if g is None:
            return
        if g.get("repeatable"):
            self._add_entry(g)
        elif g["entries"]:
            self._open_prompt("field", "New field", "Field name", "", g["entries"][0]["id"])

    def _add_entry(self, g):
        labels = []
        for e in g["entries"]:
            for f in sorted(e["fields"], key=lambda x: x.get("order", 0)):
                if f["label"] not in labels:
                    labels.append(f["label"])
        labels = labels or ["Name", "Details"]
        before = {e["id"] for e in g["entries"]}

        def fn():
            S.add_entry(self._data, g["id"])
            gg = S.find_group(self._data, g["id"])
            entry = next(e for e in gg["entries"] if e["id"] not in before)
            for label in labels:
                S.add_field(self._data, entry["id"], label, "")

        if self._mutate(fn, "Entry added"):
            new = next(e for e in S.find_group(self._data, g["id"])["entries"] if e["id"] not in before)
            for i, r in enumerate(self._sheet.rows):
                if r["type"] == "cell" and r["entryId"] == new["id"]:
                    self._sheet.set_cursor(i, 0)
                    self._set_mode("grid")
                    self._cursor_updated()
                    self.startEdit()
                    break

    @Slot()
    def addField(self):
        c = self._sheet.current()
        if c is None:
            return
        self._open_prompt("field", "New field", "Field name", "", c["entryId"])

    @Slot()
    def addSection(self):
        self._open_prompt("section", "New section", "Section name", "Repeating entries (one block per item)", "")

    def _open_prompt(self, kind, title, label, toggle, target):
        self._prompt = {"kind": kind, "title": title, "label": label, "toggle": toggle, "target": target}
        self._dialog = "prompt"
        self.promptChanged.emit()
        self.dialogChanged.emit()

    @Slot(str, bool)
    def acceptPrompt(self, text, toggle):
        text = text.strip()
        kind, target = self._prompt["kind"], self._prompt.get("target", "")
        self.closeDialog()
        if not text:
            return
        if kind == "field":
            if self._mutate(lambda: S.add_field(self._data, target, text, ""), "Field added"):
                self._cursor_to_label(target, text)
        elif kind == "section":
            def fn():
                S.add_group(self._data, text, toggle)
                if toggle:
                    g = self._data["groups"][-1]
                    S.add_entry(self._data, g["id"])
                    for label in ("Name", "Details"):
                        S.add_field(self._data, g["entries"][0]["id"], label, "")
            if self._mutate(fn, "Section added", ident=None):
                last = self._data["groups"][-1]["id"]
                for i, r in enumerate(self._sheet.rows):
                    if r["type"] == "cell" and r["sectionId"] == last:
                        self._sheet.set_cursor(i, 0)
                        self._cursor_updated()
                        break

    def _cursor_to_label(self, entry_id, label):
        for i, r in enumerate(self._sheet.rows):
            if r["type"] == "cell" and r["entryId"] == entry_id:
                for ci, c in enumerate(r["cells"]):
                    if c["label"] == label:
                        self._sheet.set_cursor(i, ci)
                        self._set_mode("grid")
                        self._cursor_updated()
                        self.startEdit()
                        return

    @Slot(str)
    def deleteSection(self, section_id):
        self._mutate(lambda: S.delete_group(self._data, section_id), "Section deleted (Ctrl+Z to undo)")

    # ------------------------------------------------------------ settings
    @Slot(str, str)
    def reextract(self, source, path):
        path = path.strip()
        ident = self._sheet.identity()
        snapshot = copy.deepcopy(self._data)
        try:
            _, warnings = S.reextract(self._data, source, path)
        except Exception as e:
            self._data = snapshot
            self._warnings = f"Error: {e}"
            self.settingsChanged.emit()
            return
        self._undo.append(snapshot)
        self._redo.clear()
        self._save()
        self._warnings = "\n".join(warnings) if warnings else "Re-extracted. Your edits and deletions were kept."
        self.settingsChanged.emit()
        self.undoStateChanged.emit()
        self._rebuild(ident=ident, fallback=self._sheet.row)

    @Slot()
    def reextractBoth(self):
        for src, path in (("resume", self._data.get("resumePath", "")),
                          ("references", self._data.get("referencesPath", ""))):
            if path:
                self.reextract(src, path)
        self._show_toast("Re-extracted resume and references")

    @Slot(str)
    def openDialog(self, name):
        self._dialog = name
        self.dialogChanged.emit()

    @Slot()
    def closeDialog(self):
        if self._dialog:
            self._dialog = ""
            self.dialogChanged.emit()
            self._refocus()

    # ------------------------------------------------------------ keyboard
    @Slot(int, int, str, bool, result=bool)
    def handleKey(self, key, mods, text, search_has_selection):
        """Returns True if the key was consumed. Called from whichever widget holds
        keyboard focus (the search box or the grid) before it processes the key."""
        if self._dialog or self._editing:
            return False
        mods &= (CTRL | ALT | SHIFT | META)
        ctrl, alt, shift = bool(mods & CTRL), bool(mods & ALT), bool(mods & SHIFT)
        plain = mods == 0
        grid = self._mode == "grid"
        free = grid or not self._search      # arrows/Home/End/Delete act on the grid, not on search text

        # --- global shortcuts
        if ctrl and not alt and key == K.Key_F:
            self._set_mode("search")
            self.focusRequested.emit(True)
            return True
        if ctrl and key == K.Key_Z and not shift:
            self.undo(); return True
        if ctrl and (key == K.Key_Y or (key == K.Key_Z and shift)):
            self.redo(); return True
        if ctrl and key == K.Key_C and not alt:
            if search_has_selection and not shift and not grid:
                return False
            self.copyRow() if shift else self.copyCurrent()
            return True
        if ctrl and not alt and not shift and key == K.Key_N:
            self.addItem(); return True
        if ctrl and shift and key == K.Key_N:
            self.addSection(); return True
        if ctrl and shift and key == K.Key_A:
            self.addField(); return True
        if ctrl and shift and key == K.Key_Delete:
            self.deleteField(); return True
        if ctrl and shift and key == K.Key_Backspace:
            self.deleteRow(); return True
        if ctrl and not shift and key == K.Key_R:
            self.resetField(); return True
        if ctrl and key == K.Key_Comma:
            self.openDialog("settings"); return True
        if key == K.Key_F5:
            self.reextractBoth(); return True
        if key == K.Key_F1 or (ctrl and key in (K.Key_Slash, K.Key_Question)):
            self.openDialog("shortcuts"); return True
        if ctrl and key == K.Key_Q:
            QGuiApplication.quit(); return True
        if key == K.Key_F2:
            self.startEdit(); return True

        # --- Enter: from the search bar it hands focus to the first cell; in the grid it copies
        if key in (K.Key_Return, K.Key_Enter) and plain:
            if grid:
                self.copyCurrent()
            else:
                first = self._sheet.first_cell_row()
                if first >= 0:
                    self._sheet.set_cursor(first, 0)
                    self._set_mode("grid")
                    self._cursor_updated()
            return True

        # --- Escape: grid -> search bar; search bar -> clear the text
        if key == K.Key_Escape and plain:
            if grid:
                self._set_mode("search")
                self.focusRequested.emit(False)
            elif self._search:
                self.setSearch("")
            return True

        # --- typing in the grid starts a search
        if grid and text and not (ctrl or alt or META & mods) and text.isprintable():
            self._set_mode("search")
            self.focusRequested.emit(False)
            self.typeIntoSearch.emit(text)
            return True

        # --- navigation: Alt = ends, Ctrl = sections, plain = one step
        arrows = {K.Key_Up: ("v", -1, "up"), K.Key_Down: ("v", 1, "down"),
                  K.Key_Left: ("h", -1, "left"), K.Key_Right: ("h", 1, "right")}
        if key in arrows and not (shift or META & mods):
            axis, d, name = arrows[key]
            if alt and not ctrl:
                self._sheet.jump_edge(name)
            elif ctrl and not alt:
                self._sheet.jump_section(d)
            elif plain:
                if axis == "h" and not free:
                    return False            # caret movement inside the search text
                if axis == "v":
                    self._sheet.move_vertical(d)
                else:
                    self._sheet.move_horizontal(d)
            else:
                return False
            self._cursor_updated()
            return True
        if key in (K.Key_Home, K.Key_End) and plain and free:
            self._sheet.jump_edge("left" if key == K.Key_Home else "right")
            self._cursor_updated(); return True
        if key in (K.Key_Home, K.Key_End) and ctrl and not alt:
            self._sheet.jump_edge("up" if key == K.Key_Home else "down")
            self._cursor_updated(); return True
        if key in (K.Key_PageUp, K.Key_PageDown) and plain:
            self._sheet.page(-1 if key == K.Key_PageUp else 1)
            self._cursor_updated(); return True
        if key == K.Key_Tab and not ctrl and not alt:
            self._tab(-1 if shift else 1); return True
        if key == K.Key_Backtab:
            self._tab(-1); return True
        if key == K.Key_Delete and plain and free:
            self.clearValue(); return True
        return False

    def _tab(self, d):
        if not self._sheet.move_horizontal(d):
            if d > 0 and self._sheet.move_vertical(1):
                self._sheet.col = self._sheet.want = 0
            elif d < 0 and self._sheet.move_vertical(-1):
                self._sheet.col = self._sheet.want = self._sheet.last_col()
        self._cursor_updated()
