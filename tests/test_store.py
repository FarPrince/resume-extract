"""Headless tests for the parser and the re-extract merge (no Qt)."""
import copy
import json
import os
import stat
import sys
import tempfile
import zipfile
from xml.sax.saxutils import escape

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



def make_docx(path, lines):
    """lines: (text, bold, bullet); tabs in text separate columns."""
    body = ""
    for text, bold, bullet in lines:
        runs = "<w:r><w:tab/></w:r>".join(
            f"<w:r>{'<w:rPr><w:b/></w:rPr>' if bold else ''}<w:t>{escape(part)}</w:t></w:r>"
            for part in text.split("\t"))
        body += f"<w:p>{'<w:pPr><w:numPr/></w:pPr>' if bullet else ''}{runs}</w:p>"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{P.W_NS}"><w:body>{body}</w:body></w:document>')


# --- parser, on a made-up resume laid out like the current one
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "r.docx")
    make_docx(path, [
        ("Sam Example", True, False), ("Boston, MA | sam@example.com | (555) 010-0100", False, False),
        ("EDUCATION", True, False), ("Example High\tBoston, MA", True, False), ("GPA: 4.0", True, True),
        ("EXTRACURRICULAR ACTIVITIES", True, False), ("Lab, Research\tRemote", True, False),
        ("Assistant, “A Very Long\tJan 2025 – May 2025", False, False), ("Project Title”", False, False),
        ("Found things", True, True),
        ("Assistant, “Wrapped   Sep 2025 – Dec 2025Title”", False, False),
        ("SKILLS & INTERESTS", True, False), ("Interests: chess, maps", True, True),
    ])
    groups, warnings = P.parse_resume(path)
    by_id = {g["id"]: g for g in groups}
    check("sections of the new layout recognised", list(by_id) ==
          ["personal-info", "education", "extracurricular-experiences", "additional"] and not warnings)
    check("sections keep the resume's names", [g["label"] for g in groups][2:] ==
          ["Extracurricular Activities", "Skills & Interests"])
    check("a bold GPA bullet is a field, not a section",
          any(f["label"] == "GPA" and f["value"] == "4.0" for f in by_id["education"]["entries"][0]["fields"]))
    titles = [{f["label"]: f["value"] for f in e["fields"]} for e in by_id["extracurricular-experiences"]["entries"]]
    check("wrapped titles are rejoined and dates pulled out",
          [(t["Title"], t["Dates"]) for t in titles] ==
          [("Assistant, “A Very Long Project Title”", "Jan 2025 – May 2025"),
           ("Assistant, “Wrapped Title”", "Sep 2025 – Dec 2025")])

    limit, P.MAX_PART_BYTES = P.MAX_PART_BYTES, 100
    try:
        P.extract_paragraphs(path)
        check("an oversized document is refused", False)
    except ValueError:
        check("an oversized document is refused", True)
    P.MAX_PART_BYTES = limit

    # --- default document location
    os.environ.pop("RC_TEST_DOC", None)
    os.mkdir(os.path.join(tmp, "Docs"))
    old, new = os.path.join(tmp, "r.docx"), os.path.join(tmp, "Docs", "r.docx")
    check("falls back to the old place", S.default_document("RC_TEST_DOC", "r.docx", tmp) == old)
    make_docx(new, [])
    check("prefers Docs/", S.default_document("RC_TEST_DOC", "r.docx", tmp) == new)
    os.environ["RC_TEST_DOC"] = "/elsewhere.docx"
    check("the env var wins", S.default_document("RC_TEST_DOC", "r.docx", tmp) == "/elsewhere.docx")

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
check("multi-title entries split", sum(1 for e in S.find_group(data, "extracurricular-experiences")["entries"] if "economic-development-group" in e["id"]) == 3)
check("sections of the current resume", order == ["personal-info", "education", "professional-experiences",
      "extracurricular-experiences", "additional", "references", "application-questions"])
check("every experience entry has dates", all(any(f["label"] == "Dates" for f in e["fields"])
      for gid in ("professional-experiences", "extracurricular-experiences")
      for e in S.find_group(data, gid)["entries"]))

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
