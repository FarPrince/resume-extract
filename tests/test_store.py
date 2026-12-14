"""Headless tests for the parser and the re-extract merge (no Qt)."""
import copy
import json
import os
import stat
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "src"))
import cli as C
import parser as P
import realdocs
import store as S

RESUME, REFS = realdocs.RESUME, realdocs.REFS


def check(label, cond):
    print(("PASS " if cond else "FAIL ") + label)
    if not cond:
        raise SystemExit(1)


def mode(path):
    return stat.S_IMODE(os.stat(path).st_mode)


# --- data files are private (no real documents needed)
os.umask(0o022)
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "new", "data.json")
    S.save(path, S.new_document("", ""))
    check("data.json is written 0600", mode(path) == 0o600)
    check("a new data folder is 0700", mode(os.path.dirname(path)) == 0o700)
    os.chmod(path, 0o644)
    S.load(path)
    check("loading tightens an old world-readable file", mode(path) == 0o600)
    os.chmod(path, 0o644)
    C.save_with_backup(path, S.new_document("", ""))
    check("the backup is 0600", mode(path + ".bak") == 0o600 and mode(path) == 0o600)
    check("no temp files left behind", sorted(os.listdir(os.path.dirname(path))) == ["data.json", "data.json.bak"])
    with open(path, encoding="utf-8") as f:
        check("a saved document passes the shape check", S.is_valid_document(json.load(f)))

for bad in ([], {}, {"groups": {}}, {"groups": [1]}, {"groups": [{"id": "a", "label": "A", "entries": [{}]}]}):
    check(f"malformed document rejected: {bad}", not S.is_valid_document(bad))

realdocs.require()

data, _ = S.build_initial_data(RESUME, REFS)
order = [g["id"] for g in data["groups"]]
GPA = "education__new-york-university-leonard-n-stern-school-of-business__gpa"

_, _, phone = S.find_field(data, "phone")
import re
check("phone parsed with parentheses", re.fullmatch(r"\(\d{3}\) \d{3}-\d{4}", phone["value"]) is not None)
ORIG_PHONE = phone["value"]
refs = S.find_group(data, "references")
check("9 references incl. phone-only entries", len(refs["entries"]) == 9)
check("chip labels are readable", any(f["label"] == "Interests 1" for f in S.find_group(data, "additional")["entries"][0]["fields"]))
check("dual-title entries split", sum(1 for e in S.find_group(data, "extracurricular-experiences")["entries"] if "economic-development-group" in e["id"]) == 2)

d = copy.deepcopy(data); S.patch_field(d, "phone", value="555"); S.reextract(d, "resume", RESUME)
check("edit survives re-extract", S.find_field(d, "phone")[2]["value"] == "555")

d = copy.deepcopy(data); S.delete_field(d, "phone"); S.reextract(d, "resume", RESUME)
check("deleted field stays deleted", S.find_field(d, "phone")[2] is None)

d = copy.deepcopy(data); before = copy.deepcopy(S.find_group(d, "references")); S.reextract(d, "resume", RESUME)
check("resume re-extract leaves references alone", S.find_group(d, "references") == before)
d = copy.deepcopy(data); before = copy.deepcopy(S.find_group(d, "education")); S.reextract(d, "references", REFS)
check("references re-extract leaves education alone", S.find_group(d, "education") == before)

d = copy.deepcopy(data); S.add_group(d, "Certifications", True); S.reextract(d, "resume", RESUME)
check("manual section survives re-extract", S.find_group(d, "certifications") is not None)

d = copy.deepcopy(data); S.patch_field(d, "phone", value="000"); S.reset_field(d, "phone")
check("reset restores resume value", S.find_field(d, "phone")[2]["value"] == ORIG_PHONE)

d = copy.deepcopy(data); S.reextract(d, "resume", RESUME); S.reextract(d, "references", REFS)
check("re-extract keeps section order", [g["id"] for g in d["groups"]] == order)

print("ALL STORE TESTS PASSED")
