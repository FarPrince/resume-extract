"""CLI updater tests, including live-reload of a running app."""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as T

CLI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "cli.py")
RESUME = "/path/to/Applications/Resume.docx"
REFS = "/path/to/Applications/References.docx"
fails = []


def check(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + (f"   [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(label)


def cli(data, *args):
    r = subprocess.run([sys.executable, "-I", CLI, "--data", data, *args], capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


# --- create, then re-update with no changes
d = os.path.join(T.SCRATCH, "cli", "data.json")
os.makedirs(os.path.dirname(d))
rc, out, err = cli(d, "update", "--resume", RESUME, "--references", REFS)
check("update creates the data file", rc == 0 and os.path.exists(d) and "Created" in out, err)
rc, out, err = cli(d, "update", "--resume", RESUME)
check("re-update with the same file changes nothing", rc == 0 and "added 0, removed 0, changed 0" in out, out)

# --- set / edits survive update
rc, out, err = cli(d, "set", "--section", "Personal Info", "--label", "LinkedIn URL", "--value", "https://linkedin.com/in/x")
check("set fills a blank template field", rc == 0 and out.startswith("updated"), out + err)
rc, out, err = cli(d, "set", "--section", "Personal Info", "--label", "LinkedIn URL", "--value", "https://linkedin.com/in/x")
check("setting the same value again is a no-op", out.startswith("unchanged"), out)
rc, out, err = cli(d, "set", "--section", "Professional Experiences", "--entry", "Treasury", "--label", "Dates", "--value", "Jun 2025 - Sep 2025")
check("set on a repeating section picks the entry", rc == 0 and "updated" in out, out + err)
rc, out, err = cli(d, "set", "--section", "Professional Experiences", "--label", "Dates", "--value", "x")
check("repeating section without --entry is an error that lists entries", rc == 1 and "Treasury Intern" in err, err[:120])
rc, out, err = cli(d, "set", "--section", "Nope", "--label", "a", "--value", "b")
check("unknown section is an error that lists sections", rc == 1 and "Personal Info" in err, err[:120])
rc, out, err = cli(d, "update", "--resume", RESUME)
rc2, shown, _ = cli(d, "show", "--section", "Personal Info")
check("manual edits survive update", "https://linkedin.com/in/x" in shown)
check("edited fields are marked", "* LinkedIn URL" in shown, shown[:200])
check("a backup was written", os.path.exists(d + ".bak"))

# --- apply a JSON batch, with one bad row
batch = os.path.join(T.SCRATCH, "cli", "changes.json")
json.dump([{"section": "Application Questions", "label": "Desired Salary", "value": "$85,000"},
           {"section": "Personal Info", "label": "City", "value": "Brooklyn"},
           {"section": "Bogus", "label": "x", "value": "y"}], open(batch, "w"))
rc, out, err = cli(d, "apply", batch)
check("apply reports the bad row and exits non-zero", rc == 1 and "#3" in err, err)
rc, shown, _ = cli(d, "show", "--section", "Application Questions")
check("good rows in the batch were still applied", "Desired Salary: $85,000" in shown)

# --- a missing file is a clean error
rc, out, err = cli(d, "update", "--resume", "/nonexistent/file.docx")
check("missing file is a clean error", rc == 1 and "not found" in err.lower(), err)
data_after = json.load(open(d))
check("a failed update leaves data intact", any(g["id"] == "personal-info" for g in data_after["groups"]))

# --- running app live-reloads an external change
app, engine, ctl, win = T.boot()
sh = ctl._sheet
cities = [c for r in sh.rows if r["type"] == "cell" for c in r["cells"] if c["label"] == "City"]
check("app shows the original city", cities and cities[0]["text"] == "New York")
rc, out, err = cli(ctl.dataPath, "set", "--section", "Personal Info", "--label", "City", "--value", "Austin")
T.pump(900)
cities = [c for r in sh.rows if r["type"] == "cell" for c in r["cells"] if c["label"] == "City"]
check("running app picked up the CLI change", cities and cities[0]["text"] == "Austin", str(cities))
check("app announced the outside update", "outside" in ctl.toastText.lower(), ctl.toastText)
T.key(win, T.Qt.Key.Key_Z, T.Qt.KeyboardModifier.ControlModifier)
cities = [c for r in sh.rows if r["type"] == "cell" for c in r["cells"] if c["label"] == "City"]
check("Ctrl+Z in the app reverts the external update", cities[0]["text"] == "New York", str(cities))

print("\nFAILURES:", fails if fails else "none")
