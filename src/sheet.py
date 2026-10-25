"""Pure-Python spreadsheet layer: turns the group/entry/field document into
a flat list of display rows, and implements cursor navigation over them.
No Qt imports, so it can be tested headlessly."""

def _cell(field, entry, q=""):
    value = field.get("value") or ""
    match = bool(q) and (q in value.lower() or q in (field.get("label") or "").lower())
    return {
        "text": value,
        "fieldId": field["id"],
        "entryId": entry["id"],
        "label": field.get("label", ""),
        "source": field.get("source", ""),
        "editable": True,
        "isLabel": False,
        "match": match,
        "empty": value == "",
    }


def _field_matches(field, q):
    return q in (field.get("value") or "").lower() or q in (field.get("label") or "").lower()


def _entry_matches(entry, q):
    return any(_field_matches(f, q) for f in entry["fields"])


def _grid_rows(g, entry, fields, q, cols, repeatable):
    """Rows of up to `cols` cells for one entry's fields."""
    rows = []
    for start in range(0, len(fields), cols):
        chunk = fields[start:start + cols]
        rows.append({
            "type": "cell", "kind": "grid", "sectionId": g["id"], "sectionTitle": g["label"],
            "entryId": entry["id"], "entryLabel": entry["label"], "repeatable": repeatable,
            "rowNumber": start // cols + 1, "cells": [_cell(f, entry, q) for f in chunk],
            "roundTop": start == 0 and not repeatable,
            "roundBottom": start + cols >= len(fields),
        })
    return rows


def _section_rows(g, q, cols):
    title_match = bool(q) and q in g["label"].lower()
    show_all = (not q) or title_match
    repeatable = bool(g.get("repeatable"))
    entries = g["entries"]

    if repeatable:
        shown = entries if show_all else [e for e in entries if _entry_matches(e, q)]
        count = len(shown)
    else:
        flat = sorted(entries[0]["fields"] if entries else [], key=lambda x: x.get("order", 0))
        shown_fields = flat if show_all else [f for f in flat if _field_matches(f, q)]
        count = len(shown_fields)

    if q and not show_all and count == 0:
        return []

    rows = [{
        "type": "section", "sectionId": g["id"], "title": g["label"], "count": count,
        "repeatable": repeatable, "canDelete": g.get("origin") == "manual",
        "addLabel": "Add entry" if repeatable else "Add field",
    }]

    if repeatable:
        if not shown:
            rows.append({"type": "empty", "sectionId": g["id"],
                         "text": "No entries yet. Press Ctrl+N to add one."})
            return rows
        for e in shown:
            rows.append({"type": "entry", "sectionId": g["id"], "entryId": e["id"], "title": e["label"]})
            fields = sorted(e["fields"], key=lambda x: x.get("order", 0))
            if fields:
                rows.extend(_grid_rows(g, e, fields, q, cols, True))
        return rows

    if not shown_fields:
        rows.append({"type": "empty", "sectionId": g["id"],
                     "text": "No fields yet. Press Ctrl+N to add one."})
        return rows
    rows.extend(_grid_rows(g, entries[0], shown_fields, q, cols, False))
    return rows


def build_rows(data, query="", cols=4):
    """Flatten the document into display rows. Every entry is a block of cells
    that wraps into rows of `cols` cells, so the sheet never scrolls sideways."""
    q = (query or "").strip().lower()
    cols = max(1, int(cols))
    rows = []
    for g in data["groups"]:
        rows.extend(_section_rows(g, q, cols))
    return rows


class Sheet:
    """Rows plus a cursor, with spreadsheet-style navigation."""

    def __init__(self):
        self.rows = []
        self.row = -1
        self.col = 0
        self.want = 0

    def set_rows(self, rows):
        self.rows = rows
        if not self.is_cell(self.row):
            self.row = self.first_cell_row()
        self._clamp_col()

    # -- queries
    def is_cell(self, i):
        return 0 <= i < len(self.rows) and self.rows[i]["type"] == "cell"

    def cell_rows(self):
        return [i for i, r in enumerate(self.rows) if r["type"] == "cell"]

    def first_cell_row(self):
        c = self.cell_rows()
        return c[0] if c else -1

    def last_cell_row(self):
        c = self.cell_rows()
        return c[-1] if c else -1

    def section_starts(self):
        starts, seen = [], set()
        for i in self.cell_rows():
            sid = self.rows[i]["sectionId"]
            if sid not in seen:
                seen.add(sid)
                starts.append(i)
        return starts

    def current(self):
        if not self.is_cell(self.row):
            return None
        cells = self.rows[self.row]["cells"]
        return cells[self.col] if 0 <= self.col < len(cells) else None

    def last_col(self, row=None):
        r = self.row if row is None else row
        return len(self.rows[r]["cells"]) - 1 if self.is_cell(r) else 0

    def _clamp_col(self):
        if self.is_cell(self.row):
            self.col = max(0, min(self.want, self.last_col()))

    # -- movement
    def set_cursor(self, row, col):
        if not self.is_cell(row):
            return False
        self.row = row
        self.col = max(0, min(col, self.last_col()))
        self.want = self.col
        return True

    def move_vertical(self, d):
        cells = self.cell_rows()
        if not cells or self.row not in cells:
            return False
        k = cells.index(self.row) + d
        if not 0 <= k < len(cells):
            return False
        self.row = cells[k]
        self._clamp_col()
        return True

    def move_horizontal(self, d):
        if not self.is_cell(self.row):
            return False
        new = max(0, min(self.col + d, self.last_col()))
        moved = new != self.col
        self.col = new
        self.want = new
        return moved

    def jump_section(self, d):
        starts = self.section_starts()
        if not starts or not self.is_cell(self.row):
            return False
        sid = self.rows[self.row]["sectionId"]
        cur_start = next(s for s in starts if self.rows[s]["sectionId"] == sid)
        k = starts.index(cur_start)
        if d > 0:
            if k + 1 >= len(starts):
                return False
            self.row = starts[k + 1]
        else:
            if self.row != cur_start:
                self.row = cur_start
            elif k > 0:
                self.row = starts[k - 1]
            else:
                return False
        self._clamp_col()
        return True

    def jump_edge(self, direction):
        """direction: 'up' / 'down' = first/last row of sheet; 'left' / 'right' = row ends."""
        if not self.is_cell(self.row):
            return False
        if direction == "up":
            self.row = self.first_cell_row()
            self._clamp_col()
        elif direction == "down":
            self.row = self.last_cell_row()
            self._clamp_col()
        elif direction == "left":
            self.col = self.want = 0
        elif direction == "right":
            self.col = self.last_col()
            self.want = 10 ** 6
        return True

    def page(self, d, size=10):
        for _ in range(size):
            if not self.move_vertical(d):
                break
        return True

    # -- cursor identity across rebuilds
    def identity(self):
        c = self.current()
        if c is None:
            return None
        return (c["fieldId"], c["entryId"], c["label"], self.rows[self.row]["sectionId"], self.col)

    def restore(self, ident, fallback_row=0):
        if ident:
            fid, eid, label, sid, col = ident
            if fid:
                for i, r in enumerate(self.rows):
                    if r["type"] == "cell":
                        for ci, c in enumerate(r["cells"]):
                            if c["fieldId"] == fid:
                                self.row, self.col, self.want = i, ci, ci
                                return
            for i, r in enumerate(self.rows):
                if r["type"] == "cell" and r["entryId"] == eid and r["sectionId"] == sid:
                    for ci, c in enumerate(r["cells"]):
                        if c["label"] == label:
                            self.row, self.col, self.want = i, ci, ci
                            return
                    self.row, self.col = i, min(col, self.last_col(i))
                    return
        cells = self.cell_rows()
        if cells:
            nearest = min(cells, key=lambda i: abs(i - fallback_row))
            self.row = nearest
            self._clamp_col()
        else:
            self.row = -1

    def first_match(self):
        """Cursor target for a search: the first matching cell, else the first cell."""
        for i in self.cell_rows():
            for ci, c in enumerate(self.rows[i]["cells"]):
                if c.get("match"):
                    return i, ci
        first = self.first_cell_row()
        return (first, 0) if first >= 0 else (-1, 0)
