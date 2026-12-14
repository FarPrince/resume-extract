"""Where the real documents the tests read live; override with
RESUME_COPIER_RESUME / RESUME_COPIER_REFERENCES."""
import os

RESUME = os.environ.get(
    "RESUME_COPIER_RESUME", "/path/to/Applications/Docs/Resume.docx")
REFS = os.environ.get("RESUME_COPIER_REFERENCES", "/path/to/Applications/Docs/References.docx")
# The app under test reads these too.
os.environ["RESUME_COPIER_RESUME"] = RESUME
os.environ["RESUME_COPIER_REFERENCES"] = REFS


def require():
    missing = [p for p in (RESUME, REFS) if not os.path.isfile(p)]
    if missing:
        print("SKIP: real documents not found: " + ", ".join(missing))
        raise SystemExit(0)
