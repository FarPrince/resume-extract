"""Headless tests for the parser and the re-extract merge (no Qt)."""
import copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import parser as P
import store as S

RESUME = "/path/to/Applications/Resume.docx"
REFS = "/path/to/Applications/References.docx"


def check(label, cond):
    print(("PASS " if cond else "FAIL ") + label)
    if not cond:
        raise SystemExit(1)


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
