#!/bin/sh
# Registers Resume Copier's launcher entry and icons for the current user
# (~/.local/share), so the taskbar and app menu show the right icon when
# running from a source checkout. Idempotent; the RPM does this system-wide.
set -e
DIR="$(cd "$(dirname "$0")/.." && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APPS="$DATA/applications"
ID=io.github.farprince.ResumeCopier
changed=0

mkdir -p "$APPS"
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
cat > "$TMP" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Resume Copier
Comment=Keyboard-driven spreadsheet of your resume fields for job applications
Exec="$DIR/run-dev.sh"
Icon=$ID
Terminal=false
Categories=Office;
Keywords=resume;job;application;copy;
StartupWMClass=$ID
DESKTOP
if ! cmp -s "$TMP" "$APPS/$ID.desktop" 2>/dev/null; then
    cp "$TMP" "$APPS/$ID.desktop"; changed=1
fi

# Only the scalable SVG is installed: a sized PNG would win over it and stop the
# icon following the desktop accent color. Remove what older versions (named
# resume-copier) put here.
for old in "$APPS/resume-copier.desktop" "$DATA"/icons/hicolor/*/apps/resume-copier.png "$DATA"/icons/hicolor/*/apps/resume-copier.svg; do
    [ -e "$old" ] && rm -f "$old" && changed=1
done
src="$DIR/packaging/icons/hicolor/scalable/apps/$ID.svg"
dest="$DATA/icons/hicolor/scalable/apps/$ID.svg"
if ! cmp -s "$src" "$dest" 2>/dev/null; then
    mkdir -p "$(dirname "$dest")"; cp "$src" "$dest"; changed=1
fi

if [ "$changed" = 1 ]; then
    command -v kbuildsycoca6 >/dev/null 2>&1 && kbuildsycoca6 >/dev/null 2>&1 || true
    echo "Resume Copier: installed launcher entry and icons under $DATA"
fi
