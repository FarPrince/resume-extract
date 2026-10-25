---
name: update-resume
description: Update Resume Copier's fields from a new or revised resume (.docx), references sheet, or other personal details (LinkedIn URL, work authorization, salary expectations, address, a new job, etc.). Use whenever the user hands over updated resume/references/profile info or asks to refresh the Resume Copier entries.
---

# Update Resume Copier from new documents

Resume Copier keeps its data in `~/.local/share/resume-copier/data.json`. Never edit that file by
hand. Use the CLI (stdlib only, no GUI needed). Pick the command that exists:

- installed from the RPM: `resume-copier-update`
- from a checkout of this repo: `python3 src/cli.py`

Below, `CLI` means whichever of those you use. A running Resume Copier
window live-reloads the change and shows a toast, and the user can press Ctrl+Z in the app to undo.

The CLI preserves everything the user edited, added or deleted in the app when re-extracting.
Source documents (the resume and references .docx) are read-only: never modify, move or rename them.

## 1. Look at the current state
```
CLI status
CLI show            # add --section "Education" to narrow; * marks user edits
```

## 2. New or revised .docx files
Get the file paths from the user (ask if they only described them). Then:
```
CLI update --resume "/path/new-resume.docx" --references "/path/new-references.docx"
```
Either flag may be omitted. The command prints what was added (+), removed (-) and changed (~).
Summarize that diff for the user in plain language and flag anything surprising (for example a
whole section disappearing, or warnings about an unrecognized layout). Bullets match by position,
so a reordered bullet can look like a change; say so if the diff looks that way.

## 3. Anything that is not a .docx (PDF, pasted text, email, LinkedIn page, a note)
Read the source yourself, then map each value onto an existing field label using `show`.
Prefer existing labels (for example "LinkedIn URL", "Desired Salary", "Work Authorization",
"Address Line 1"). For one value:
```
CLI set --section "Personal Info" --label "LinkedIn URL" --value "https://..."
CLI set --section "Professional Experiences" --entry "Policy Intern" --label "Dates" --value "Jan 2025 – Aug 2026"
```
For several, write a JSON list to a temp file and apply it in one go:
```
[{"section": "Application Questions", "label": "Desired Salary", "value": "$85,000"},
 {"section": "Personal Info", "label": "City", "value": "Brooklyn"}]
```
`CLI apply /tmp/changes.json`. Use `--create-section` (or `"createSection": true`) only
when a genuinely new section is wanted. Repeating sections (Education, Experience, References)
need `--entry` with part of the entry title.

If the user gives a new *job or reference* that is not in any .docx, tell them the cleanest route
is adding it to their document and running step 2. Only use `set` for it if they prefer.

## 4. Report back
Say exactly what changed, quote any value you inferred rather than copied, and ask before guessing
at ambiguous mappings (two possible fields, or a value you could not find a label for).
Do not invent values that are not in the source material.

Notes: `update` writes `data.json.bak` first. Default document paths live in the app's Settings
(Ctrl+,); `update` records the paths you pass, so later `Re-extract` / F5 uses the new files.
