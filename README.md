<h1 align="center">Resume Copier</h1>

<p align="center">
  <b>Turn your resume and references into a keyboard-driven grid of copyable cells.</b><br>
  Move to a cell, press Enter, and its text is on the clipboard, ready to paste into a job application form.<br>
  Native Qt Quick app, Material 3 Expressive, no web server or browser.
</p>

<p align="center">
  <img src="docs/images/sheet.png" width="760" alt="The Resume Copier grid, with the Personal Info, Education and Professional Experiences sections laid out as cells of a sample resume">
</p>

<p align="center">
  <img src="docs/images/search.png" width="760" alt="A search for phone, showing the matching cells in Personal Info and References">
</p>

## Features

- **Keyboard first.** Search with the keyboard, Enter to jump into the grid, Enter again to copy. `phone`, Enter, Enter copies your phone number.
- **Built from your documents.** It reads your resume and references `.docx` files into sections: Personal Info, Education, Experience, Skills, References and Application Questions.
- **Editable.** Edit, add or delete cells, entries and sections. Everything is undoable, and re-extracting never overwrites your edits.
- **Copy a cell or a whole row** (tab-separated).
- **Follows your desktop:** colours come from your Plasma accent and update live, in light or dark.
- **Update with Claude.** The bundled `update-resume` skill and CLI refresh the data from a new resume.

## Run

```bash
./run-dev.sh
```

Needs `python3-pyside6` and `qt6-qtdeclarative`, both common on Fedora. Data lives in `~/.local/share/resume-copier/data.json`. The first launch parses your resume and references documents; change their paths in Settings (`Ctrl+,`).

To install it instead, build the RPM (see below) and `sudo dnf install ./dist/resume-copier-*.noarch.rpm`.

<details>
<summary><h2>The sheet</h2></summary>

Each section is a block of cells in a grid that wraps to the window width (more columns
when the window is wide, fewer when narrow), so it never scrolls sideways. Repeating
sections (Education, Experience, References) get one titled block per entry; list sections
(Personal Info, Skills & Interests, Application Questions) are a single block of fields. Every cell
shows its label above its value.

**Two focus modes.** The search bar is focused whenever the window is focused. Press
**Enter** there to jump to the first cell and move focus into the grid (the ring gets bolder
and the search bar's focus ring goes away). In the grid, **Enter copies** the cell, **Esc**
returns to search, and typing any character starts a new search. Searching jumps to the
first match, so `phone`, Enter, Enter copies your phone number.

</details>

<details>
<summary><h2>Keyboard</h2></summary>

| Keys | Action |
|---|---|
| Arrow keys | Move one cell |
| Ctrl + Arrow | Previous / next section |
| Alt + Arrow | Row start/end (Left/Right), first/last row of the sheet (Up/Down) |
| Enter | In search: jump to the first cell. In the grid: copy the cell |
| Ctrl+C / Ctrl+Shift+C | Copy the cell / the whole row (tab-separated) |
| Ctrl+F | Back to search with its text selected |
| Esc | Grid: back to search. Search: clear it. Edit/dialog: cancel |
| F2, double-click | Edit the cell (Enter saves, Tab saves and moves right) |
| Delete | Clear the cell |
| Ctrl+R | Reset the cell to the original resume value |
| Ctrl+N | Add an entry (repeating sections) or a field (list sections) |
| Ctrl+Shift+A | Add a field to the current entry |
| Ctrl+Shift+N | Add a section |
| Ctrl+Shift+Delete / Ctrl+Shift+Backspace | Delete the field / the entry |
| Ctrl+Z, Ctrl+Y | Undo / redo (everything above is undoable) |
| Tab, Shift+Tab | Next / previous cell |
| PgUp, PgDn, Ctrl+Home, Ctrl+End | Ten rows / first cell / last cell |
| F5 | Re-extract resume and references |
| Ctrl+, | Settings |
| F1, Ctrl+/ | Show shortcuts |
| Ctrl+Q | Quit |

While the search box has text, Left/Right move its caret instead of the grid.
Scrolling uses KDE's own wheel handler (Kirigami, as in System Settings and Discover), so
wheel and touchpad speed come from System Settings (Mouse / Touchpad → Scrolling speed, and
"lines per scroll" under General Behavior), not an app setting.
Cells you edited show a small corner flag. Re-extracting never overwrites your edits or
resurrects things you deleted, and never touches the other source's section.

</details>

<details>
<summary><h2>Updating from a new resume (with Claude)</h2></summary>

**In the app:** open Settings (`Ctrl+,`). If the same file was edited, press **Re-extract** (or F5).
For a new file, or details that aren't in a .docx (a PDF, LinkedIn URL, salary...), press
**Copy update prompt**, paste it into Claude Code, and fill in the paths. Claude updates your
entries and tells you what changed; the open window refreshes by itself and Ctrl+Z undoes it.

**The skill:** `.claude/skills/update-resume` (in this repo,
https://github.com/FarPrince/resume-extract/tree/main/.claude/skills/update-resume) teaches Claude
Code to run the updater, report the diff, and map non-.docx information onto the right fields.
It is picked up automatically when Claude Code runs in this folder. To use it from any folder:

```
mkdir -p ~/.claude/skills
cp -r .claude/skills/update-resume ~/.claude/skills/
```

**The CLI** (what the skill runs; `resume-copier-update` when installed from the RPM):

```
python3 src/cli.py status
python3 src/cli.py update --resume NEW_RESUME.docx --references NEW_REFERENCES.docx
python3 src/cli.py set --section "Personal Info" --label "LinkedIn URL" --value "https://..."
python3 src/cli.py apply changes.json     # [{"section", "label", "value", "entry"?}, ...]
python3 src/cli.py show                   # * marks fields you edited
```

`update` keeps your manual edits and deletions and writes `data.json.bak` first.

</details>

<details>
<summary><h2>Taskbar icon</h2></summary>

On Wayland the taskbar icon comes from a `.desktop` entry, not the window. `./run-dev.sh`
registers one for your user (`~/.local/share/applications` + icons) the first time; the RPM
installs it system-wide. Window, desktop entry and icon share the app id
`io.github.farprince.ResumeCopier`. The icon is a single scalable SVG
(`packaging/icons/hicolor/scalable/apps/io.github.farprince.ResumeCopier.svg`)
whose highlighted parts are marked `ColorScheme-Highlight`, the same mechanism Dolphin's icon
uses, so Plasma recolors it with your accent color. Only the SVG is installed on purpose: a
sized PNG would win over it and freeze the color. Plasma caches icons by name for as long as
it runs, so a redesigned icon needs a new name (or a re-login) to show up.

</details>

## Build the RPM

```
./build-rpm.sh
sudo dnf install ./dist/resume-copier-*.noarch.rpm
```

`build-rpm.sh` keeps all build output in `build/rpmbuild/` and works around
rpmbuild breaking on paths with spaces.

<details>
<summary><h2>Tests</h2></summary>

They run the real app on Qt's offscreen platform (nothing appears on screen)
against a throwaway data file:

```
python3 -I tests/test_store.py
python3 -I tests/test_keys.py
python3 -I tests/test_flows.py
python3 -I tests/test_cli.py
```

Set `RESUME_COPIER_THEME=dark` (or `light`) to force a theme; by default it
follows the desktop color scheme. The Material colors are generated from the desktop accent
color (`src/palette.py`, M3 tonal-spot recipe) and update live when the accent changes, e.g.
with Plasma's accent-from-wallpaper.

</details>

<details>
<summary><h2>Layout</h2></summary>

```
src/        main.py (app), controller.py (Qt glue + keys), sheet.py (rows + navigation),
            store.py / parser.py / taxonomy.py (data), cli.py (updater), qml/ (UI)
packaging/  RPM spec, desktop entry, icons, launcher scripts
.claude/    update-resume skill for Claude Code
tests/      offscreen UI tests + headless data tests
```

</details>

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
