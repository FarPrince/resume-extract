"""Data persistence, mutation, and the origin-scoped re-extract merge
algorithm. Storage is a single JSON file, written atomically."""
import copy
import json
import os
import tempfile
import time

import parser as P
import taxonomy


def default_data_dir():
    xdg = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(xdg, "resume-copier")


def default_data_path():
    return os.path.join(default_data_dir(), "data.json")


DOCUMENTS_DIR = os.path.expanduser("~/Documents/Applications")


def default_document(env, name, base=DOCUMENTS_DIR):
    """$env if set, else the file in Docs/, else in its old place one level up."""
    if os.environ.get(env):
        return os.environ[env]
    current, old = os.path.join(base, "Docs", name), os.path.join(base, name)
    return old if not os.path.isfile(current) and os.path.isfile(old) else current


def new_document(resume_path, references_path):
    return {
        "resumePath": resume_path,
        "referencesPath": references_path,
        "templateSeeded": False,
        "lastExtractedAt": {},
        "deletedResumeIds": {"groups": [], "entries": [], "fields": []},
        "groups": [],
    }


def load(path):
    if not os.path.exists(path):
        return None
    _make_private(path, 0o600)   # files written by older releases were world-readable
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _make_private(path, mode):
    try:
        if os.stat(path).st_mode & 0o777 != mode:
            os.chmod(path, mode)
    except OSError:
        pass


def write_private(path, payload):
    """Atomically replace `path` with `payload` (bytes), readable by the owner only."""
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, mode=0o700, exist_ok=True)
    # Only tighten our own folder; --data may point into a directory we don't own.
    if os.path.abspath(folder) == os.path.abspath(default_data_dir()):
        _make_private(folder, 0o700)
    fd, tmp_path = tempfile.mkstemp(prefix=".data-", suffix=".tmp", dir=folder)  # 0600
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(payload)
        os.replace(tmp_path, path)
    except BaseException:
        os.unlink(tmp_path)
        raise


def save(path, data):
    write_private(path, json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8"))


def is_valid_document(data):
    """True if `data` has the shape the sheet needs to draw it."""
    def items(obj, key, required):
        value = obj.get(key)
        if isinstance(value, list) and all(
                isinstance(x, dict) and all(isinstance(x.get(k), str) for k in required) for x in value):
            return value
        return None

    if not isinstance(data, dict):
        return False
    groups = items(data, "groups", ("id", "label"))
    if groups is None:
        return False
    for g in groups:
        entries = items(g, "entries", ("id", "label"))
        if entries is None or any(items(e, "fields", ("id", "key", "label")) is None for e in entries):
            return False
    return True


def seed_templates(data):
    """Merge blank template fields into personal-info and add the
    application-questions group. Idempotent guard via templateSeeded."""
    if data.get("templateSeeded"):
        return data

    personal = find_group(data, "personal-info")
    if personal is None:
        entry = P.make_entry("personal-info", "Personal Info", [])
        personal = P.make_group("personal-info", "Personal Info", "resume", False, None, [entry])
        data["groups"].insert(0, personal)

    entry = personal["entries"][0] if personal["entries"] else None
    if entry is None:
        entry = P.make_entry("personal-info", "Personal Info", [])
        personal["entries"].append(entry)

    existing_keys = {f["key"] for f in entry["fields"]}
    start_order = max([f.get("order", 0) for f in entry["fields"]], default=-1) + 1
    for field in taxonomy.personal_info_template_fields(start_order):
        if field["key"] not in existing_keys:
            entry["fields"].append(field)

    if find_group(data, "application-questions") is None:
        data["groups"].append(taxonomy.build_application_questions_group())

    data["templateSeeded"] = True
    return data


# ---------------------------------------------------------------------
# Lookup helpers

def find_group(data, group_id):
    for g in data["groups"]:
        if g["id"] == group_id:
            return g
    return None


def find_entry(data, entry_id):
    for g in data["groups"]:
        for e in g["entries"]:
            if e["id"] == entry_id:
                return g, e
    return None, None


def find_field(data, field_id):
    for g in data["groups"]:
        for e in g["entries"]:
            for f in e["fields"]:
                if f["id"] == field_id:
                    return g, e, f
    return None, None, None


# ---------------------------------------------------------------------
# Mutations

def patch_field(data, field_id, value=None, label=None):
    g, e, f = find_field(data, field_id)
    if f is None:
        raise ValueError(f"Field not found: {field_id}")
    if f["source"] != "manual":
        f["resumeValue"] = f["value"]
        f["source"] = "manual"
    if value is not None:
        f["value"] = value
    if label is not None:
        f["label"] = label
    return data


def reset_field(data, field_id):
    g, e, f = find_field(data, field_id)
    if f is None:
        raise ValueError(f"Field not found: {field_id}")
    if f.get("resumeValue") is not None:
        f["value"] = f["resumeValue"]
        f["source"] = "resume" if g and g.get("origin") in ("resume", "references") else "manual"
    return data


def _tombstones(data):
    return data.setdefault("deletedResumeIds", {"groups": [], "entries": [], "fields": []})


def delete_field(data, field_id):
    g, e, f = find_field(data, field_id)
    if f is None:
        raise ValueError(f"Field not found: {field_id}")
    e["fields"] = [x for x in e["fields"] if x["id"] != field_id]
    if f.get("source") in ("resume", "references"):
        _tombstones(data)["fields"].append(field_id)
    return data


def add_field(data, entry_id, label, value):
    g, e = find_entry(data, entry_id)
    if e is None:
        raise ValueError(f"Entry not found: {entry_id}")
    order = max([x.get("order", 0) for x in e["fields"]], default=-1) + 1
    field_id = P.unique_slug(f"{entry_id}__{P.slugify(label)}", {x["id"] for x in e["fields"]})
    field = P.make_field(field_id, label, value, source="manual", order=order)
    field["resumeValue"] = None
    e["fields"].append(field)
    return data


def add_entry(data, group_id, label=None):
    g = find_group(data, group_id)
    if g is None:
        raise ValueError(f"Group not found: {group_id}")
    existing_ids = {e["id"] for e in g["entries"]}
    entry_id = P.unique_slug(f"{group_id}__new-entry", existing_ids)
    entry = P.make_entry(entry_id, label or "New Entry", [], source="manual")
    g["entries"].append(entry)
    return data


def delete_entry(data, entry_id):
    g, e = find_entry(data, entry_id)
    if e is None:
        raise ValueError(f"Entry not found: {entry_id}")
    g["entries"] = [x for x in g["entries"] if x["id"] != entry_id]
    if e.get("source") in ("resume", "references"):
        _tombstones(data)["entries"].append(entry_id)
    return data


def add_group(data, label, repeatable):
    existing_ids = {g["id"] for g in data["groups"]}
    group_id = P.unique_slug(P.slugify(label), existing_ids)
    primary_key = None
    entries = []
    if not repeatable:
        entries = [P.make_entry(group_id, label, [], source="manual")]
    group = P.make_group(group_id, label, "manual", repeatable, primary_key, entries)
    data["groups"].append(group)
    return data


def delete_group(data, group_id):
    g = find_group(data, group_id)
    if g is None:
        raise ValueError(f"Group not found: {group_id}")
    data["groups"] = [x for x in data["groups"] if x["id"] != group_id]
    if g.get("origin") != "manual":
        _tombstones(data)["groups"].append(group_id)
    return data


# ---------------------------------------------------------------------
# Re-extract merge, scoped strictly to groups of a matching origin.

def _entry_has_manual_content(entry):
    if entry.get("source") not in ("resume", "references"):
        return True
    return any(f.get("source") not in ("resume", "references") for f in entry["fields"])


def _group_has_manual_content(group):
    return any(_entry_has_manual_content(e) for e in group["entries"])


def _merge_entry(old_entry, fresh_entry, tomb_fields):
    if old_entry is None:
        return fresh_entry
    fresh_fields_by_id = {f["id"]: f for f in fresh_entry["fields"]}
    old_fields_by_id = {f["id"]: f for f in old_entry["fields"]}

    merged_fields = []
    for ff in fresh_entry["fields"]:
        fid = ff["id"]
        if fid in tomb_fields:
            continue
        of = old_fields_by_id.get(fid)
        if of is None:
            merged_fields.append(ff)
        elif of.get("source") in ("resume", "references"):
            merged_fields.append(ff)
        else:
            merged_fields.append(of)

    for fid, of in old_fields_by_id.items():
        if fid in fresh_fields_by_id or fid in tomb_fields:
            continue
        if of.get("source") not in ("resume", "references"):
            merged_fields.append(of)

    merged = dict(old_entry)
    merged["fields"] = merged_fields
    merged["label"] = fresh_entry.get("label", old_entry.get("label"))
    merged["source"] = fresh_entry.get("source", old_entry.get("source"))
    return merged


def _merge_group(old_group, fresh_group, tomb_entries, tomb_fields):
    if not old_group.get("repeatable"):
        old_entry = old_group["entries"][0] if old_group["entries"] else None
        fresh_entry = fresh_group["entries"][0] if fresh_group["entries"] else None
        merged_entry = _merge_entry(old_entry, fresh_entry, tomb_fields)
        new_group = dict(fresh_group)
        new_group["entries"] = [merged_entry] if merged_entry else []
        return new_group

    fresh_entries_by_id = {e["id"]: e for e in fresh_group["entries"]}
    old_entries_by_id = {e["id"]: e for e in old_group["entries"]}

    merged_entries = []
    for fresh_entry in fresh_group["entries"]:
        eid = fresh_entry["id"]
        if eid in tomb_entries:
            continue
        old_entry = old_entries_by_id.get(eid)
        merged_entries.append(_merge_entry(old_entry, fresh_entry, tomb_fields))

    for eid, old_entry in old_entries_by_id.items():
        if eid in fresh_entries_by_id or eid in tomb_entries:
            continue
        if _entry_has_manual_content(old_entry):
            merged_entries.append(old_entry)

    new_group = dict(fresh_group)
    new_group["entries"] = merged_entries
    return new_group


def merge_extracted(data, fresh_groups, origin):
    """Reconcile only groups whose origin matches `origin`. Every other
    existing group passes through completely untouched."""
    tomb = _tombstones(data)
    tomb_groups = set(tomb["groups"])
    tomb_entries = set(tomb["entries"])
    tomb_fields = set(tomb["fields"])

    old_scoped_by_id = {g["id"]: g for g in data["groups"] if g.get("origin") == origin}
    fresh_by_id = {g["id"]: g for g in fresh_groups}

    merged_groups = []
    for fresh_group in fresh_groups:
        gid = fresh_group["id"]
        if gid in tomb_groups:
            continue
        old_group = old_scoped_by_id.get(gid)
        if old_group is None:
            merged_groups.append(fresh_group)
        else:
            merged_groups.append(_merge_group(old_group, fresh_group, tomb_entries, tomb_fields))

    for gid, old_group in old_scoped_by_id.items():
        if gid in fresh_by_id or gid in tomb_groups:
            continue
        if _group_has_manual_content(old_group):
            merged_groups.append(old_group)

    # Keep the existing section order; groups new to this extraction go last.
    merged_by_id = {g["id"]: g for g in merged_groups}
    ordered, placed = [], set()
    for g in data["groups"]:
        if g.get("origin") != origin:
            ordered.append(g)
        elif g["id"] in merged_by_id:
            ordered.append(merged_by_id[g["id"]])
            placed.add(g["id"])
    ordered.extend(g for g in merged_groups if g["id"] not in placed)
    data["groups"] = ordered
    return data


def reextract(data, source, path):
    """source: 'resume' or 'references'. Validates path, runs the
    matching parser, merges scoped to that origin, updates timestamps."""
    if not path or not os.path.isfile(path):
        raise ValueError(f"File not found: {path}")
    if not path.lower().endswith(".docx"):
        raise ValueError(f"Not a .docx file: {path}")

    if source == "resume":
        fresh_groups, warnings = P.parse_resume(path)
        data["resumePath"] = path
    elif source == "references":
        fresh_group, warnings = P.parse_references(path)
        fresh_groups = [fresh_group] if fresh_group else []
        data["referencesPath"] = path
    else:
        raise ValueError(f"Unknown source: {source}")

    merge_extracted(data, fresh_groups, source)
    data.setdefault("lastExtractedAt", {})[source] = time.strftime("%Y-%m-%dT%H:%M:%S")
    return data, warnings


def build_initial_data(resume_path, references_path):
    data = new_document(resume_path, references_path)
    warnings = []

    if resume_path and os.path.isfile(resume_path):
        resume_groups, resume_warnings = P.parse_resume(resume_path)
        data["groups"].extend(resume_groups)
        warnings.extend(resume_warnings)
        data.setdefault("lastExtractedAt", {})["resume"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    else:
        warnings.append(f"Resume file not found: {resume_path}")

    if references_path and os.path.isfile(references_path):
        ref_group, ref_warnings = P.parse_references(references_path)
        if ref_group:
            data["groups"].append(ref_group)
        warnings.extend(ref_warnings)
        data.setdefault("lastExtractedAt", {})["references"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    seed_templates(data)
    return data, warnings
