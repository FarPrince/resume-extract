#!/usr/bin/env python3
"""Headless updater for Resume Copier's data (no Qt needed).

Lets you (or Claude) refresh the sheet from a new resume / references file, or
set individual fields, without opening the app. A running app live-reloads the
change. Your manual edits and deletions are preserved on re-extract.

  cli.py status
  cli.py show [--section NAME]
  cli.py update [--resume FILE.docx] [--references FILE.docx]
  cli.py set --section NAME --label LABEL --value TEXT [--entry TEXT] [--create-section]
  cli.py apply CHANGES.json        # [{"section", "label", "value", "entry"?}, ...]
Options: --data PATH (default: ~/.local/share/resume-copier/data.json), --json
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import store as S  # noqa: E402

SCHEMA_VERSION = 2


class CliError(Exception):
    pass


def data_path(args):
    return args.data or os.environ.get("RESUME_COPIER_DATA") or S.default_data_path()


def load_data(path):
    data = S.load(path)
    if data is None:
        raise CliError(f"No data file at {path}. Run `update --resume FILE --references FILE` to create it.")
    return data


def save_with_backup(path, data):
    if os.path.exists(path):
        with open(path, "rb") as f:
            S.write_private(path + ".bak", f.read())
    data["schemaVersion"] = SCHEMA_VERSION
    S.save(path, data)


def snapshot(data):
    """{field id: (section, entry label, field label, value, source)}"""
    out = {}
    for g in data["groups"]:
        for e in g["entries"]:
            for f in e["fields"]:
                out[f["id"]] = (g["label"], e["label"], f["label"], f.get("value", ""), f.get("source", ""))
    return out


def diff(before, after):
    added = [after[i] for i in after if i not in before]
    removed = [before[i] for i in before if i not in after]
    changed = [(before[i], after[i]) for i in after if i in before and before[i][3] != after[i][3]]
    return added, removed, changed


def find_group(data, name):
    n = name.strip().lower()
    exact = [g for g in data["groups"] if g["label"].lower() == n or g["id"] == n]
    if exact:
        return exact[0]
    part = [g for g in data["groups"] if n in g["label"].lower()]
    if len(part) == 1:
        return part[0]
    names = ", ".join(g["label"] for g in data["groups"])
    raise CliError(f"Section {name!r} {'is ambiguous' if part else 'not found'}. Sections: {names}")


def find_entry(group, text):
    if not group.get("repeatable"):
        if not group["entries"]:
            raise CliError(f"Section {group['label']!r} has no entries")
        return group["entries"][0]
    if not text:
        labels = "; ".join(e["label"] for e in group["entries"])
        raise CliError(f"Section {group['label']!r} has several entries; pass --entry. Entries: {labels}")
    t = text.strip().lower()
    hits = [e for e in group["entries"] if t == e["label"].lower()] or \
           [e for e in group["entries"] if t in e["label"].lower()]
    if len(hits) != 1:
        labels = "; ".join(e["label"] for e in group["entries"])
        raise CliError(f"Entry {text!r} {'is ambiguous' if hits else 'not found'} in {group['label']!r}. Entries: {labels}")
    return hits[0]


def set_field(data, section, label, value, entry=None, create_section=False):
    try:
        group = find_group(data, section)
    except CliError:
        if not create_section:
            raise
        S.add_group(data, section, False)
        group = data["groups"][-1]
    ent = find_entry(group, entry)
    for f in ent["fields"]:
        if f["label"].lower() == label.strip().lower():
            if f.get("value") == value:
                return "unchanged", group, ent, f
            S.patch_field(data, f["id"], value=value)
            return "updated", group, ent, f
    S.add_field(data, ent["id"], label, value)
    return "added", group, ent, ent["fields"][-1]


def cmd_status(args):
    path = data_path(args)
    data = load_data(path)
    counts = {}
    manual = 0
    for g in data["groups"]:
        n = sum(len(e["fields"]) for e in g["entries"])
        counts[g["label"]] = (len(g["entries"]), n)
        manual += sum(1 for e in g["entries"] for f in e["fields"] if f.get("source") == "manual")
    info = {"dataFile": path, "resume": data.get("resumePath"), "references": data.get("referencesPath"),
            "lastExtracted": data.get("lastExtractedAt", {}), "manualEdits": manual,
            "sections": {k: {"entries": v[0], "fields": v[1]} for k, v in counts.items()}}
    if args.json:
        print(json.dumps(info, indent=2))
        return
    print(f"Data file : {path}")
    print(f"Resume    : {info['resume']}  (extracted {info['lastExtracted'].get('resume', 'never')})")
    print(f"References: {info['references']}  (extracted {info['lastExtracted'].get('references', 'never')})")
    print(f"Manual edits/additions kept across updates: {manual}")
    for k, (e, n) in counts.items():
        print(f"  {k}: {e} entr{'y' if e == 1 else 'ies'}, {n} fields")


def cmd_show(args):
    data = load_data(data_path(args))
    groups = [find_group(data, args.section)] if args.section else data["groups"]
    if args.json:
        print(json.dumps([{"section": g["label"], "repeatable": g.get("repeatable", False),
                           "entries": [{"entry": e["label"], "fields": {f["label"]: f.get("value", "") for f in e["fields"]}}
                                       for e in g["entries"]]} for g in groups], indent=2, ensure_ascii=False))
        return
    for g in groups:
        print(f"== {g['label']}")
        for e in g["entries"]:
            if g.get("repeatable"):
                print(f"  -- {e['label']}")
            for f in e["fields"]:
                mark = "*" if f.get("source") == "manual" else " "
                print(f"  {mark} {f['label']}: {f.get('value', '')}")
    print("(* = edited/added by you; preserved on update)")


def cmd_update(args):
    if not (args.resume or args.references):
        raise CliError("Nothing to do: pass --resume and/or --references")
    path = data_path(args)
    data = S.load(path)
    created = data is None
    if created:
        data, warnings = S.build_initial_data(args.resume, args.references)
        all_warnings = list(warnings)
        before = {}
    else:
        before = snapshot(data)
        all_warnings = []
        for source, file in (("resume", args.resume), ("references", args.references)):
            if file:
                _, w = S.reextract(data, source, os.path.abspath(file))
                all_warnings += w
    after = snapshot(data)
    save_with_backup(path, data)
    added, removed, changed = diff(before, after)
    result = {"created": created, "added": len(added), "removed": len(removed), "changed": len(changed),
              "warnings": all_warnings,
              "details": {"added": [list(a[:4]) for a in added], "removed": [list(r[:4]) for r in removed],
                          "changed": [[b[0], b[1], b[2], b[3], a[3]] for b, a in changed]}}
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return
    print("Created new data file." if created else "Updated from the new files (your edits and deletions were kept).")
    print(f"  added {len(added)}, removed {len(removed)}, changed {len(changed)} fields")
    for s, e, l, v, _ in added:
        print(f"  + {s} / {e} / {l}: {v}")
    for s, e, l, v, _ in removed:
        print(f"  - {s} / {e} / {l}: {v}")
    for b, a in changed:
        print(f"  ~ {b[0]} / {b[1]} / {b[2]}: {b[3]!r} -> {a[3]!r}")
    for w in all_warnings:
        print(f"  warning: {w}")


def cmd_set(args):
    path = data_path(args)
    data = load_data(path)
    status, group, ent, f = set_field(data, args.section, args.label, args.value, args.entry, args.create_section)
    if status != "unchanged":
        save_with_backup(path, data)
    print(f"{status}: {group['label']} / {ent['label'] if group.get('repeatable') else '-'} / {f['label']} = {args.value!r}")


def cmd_apply(args):
    path = data_path(args)
    data = load_data(path)
    with open(args.file, encoding="utf-8") as fh:
        changes = json.load(fh)
    if not isinstance(changes, list):
        raise CliError("The JSON file must contain a list of {section, label, value, entry?} objects")
    results, errors = [], []
    for i, c in enumerate(changes):
        try:
            status, group, ent, f = set_field(data, c["section"], c["label"], c["value"], c.get("entry"),
                                              bool(c.get("createSection")))
            results.append((status, group["label"], f["label"], c["value"]))
        except (CliError, KeyError) as e:
            errors.append(f"#{i + 1}: {e}")
    if results and any(r[0] != "unchanged" for r in results):
        save_with_backup(path, data)
    for status, sec, label, value in results:
        print(f"{status}: {sec} / {label} = {value!r}")
    for e in errors:
        print(f"error {e}", file=sys.stderr)
    if errors:
        raise CliError(f"{len(errors)} change(s) were not applied")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", help="data file (default: ~/.local/share/resume-copier/data.json)")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    s = sub.add_parser("show"); s.add_argument("--section")
    u = sub.add_parser("update"); u.add_argument("--resume"); u.add_argument("--references")
    st = sub.add_parser("set")
    st.add_argument("--section", required=True); st.add_argument("--label", required=True)
    st.add_argument("--value", required=True); st.add_argument("--entry")
    st.add_argument("--create-section", action="store_true")
    a = sub.add_parser("apply"); a.add_argument("file")
    args = p.parse_args(argv)
    try:
        {"status": cmd_status, "show": cmd_show, "update": cmd_update, "set": cmd_set, "apply": cmd_apply}[args.cmd](args)
    except (CliError, ValueError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
