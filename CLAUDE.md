# Resume Copier

Native PySide6 / Qt Quick app (Material 3 Expressive) that turns a resume + references .docx into a
keyboard-driven grid of copyable cells. Packaged as an RPM for Fedora.

- Run from source: `./run-dev.sh` (also registers a per-user launcher entry and icons)
- Tests (offscreen, nothing shown on screen): `python3 -I tests/test_store.py`, `tests/test_keys.py`, `tests/test_flows.py`, `tests/test_cli.py`, `tests/test_accent.py`, `tests/test_qml_cache.py`
- Build RPM: `./build-rpm.sh` (output in `dist/`); the user installs it themselves
- Updating data from new documents: use the `update-resume` skill / `src/cli.py`. Never hand-edit `data.json`.

Conventions
- Source `.docx` files are read-only inputs. The user's data lives in `~/.local/share/resume-copier/data.json`; tests use temp files.
- Run GUI checks headless via `tests/harness.py`; don't open windows on the user's screen.
- QML color tokens are named `fg*`, not `on*` (an `on<Name>` property that matches another property silently resolves to black).
- rpmbuild breaks on paths with spaces; `build-rpm.sh` works around it.
- Qt's compiled-QML cache is keyed by path + mtime; RPM-packaged files can share one timestamp across releases, which made upgrades run the old UI. `main.py` disables the cache and the spec doesn't clamp mtimes; `tests/test_qml_cache.py` guards it. When verifying an installed copy, remember stale caches can hide changes.
