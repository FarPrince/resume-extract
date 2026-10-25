#!/bin/sh
# Registers Resume Copier's launcher entry and icons for the current user
# (~/.local/share), so the taskbar and app menu show the right icon when
# running from a source checkout. Idempotent; the RPM does this system-wide.
set -e
DIR="$(cd "$(dirname "$0")/.." && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APPS="$DATA/applications"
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
Icon=resume-copier
Terminal=false
Categories=Office;
Keywords=resume;job;application;copy;
StartupWMClass=resume-copier
DESKTOP
if ! cmp -s "$TMP" "$APPS/resume-copier.desktop" 2>/dev/null; then
    cp "$TMP" "$APPS/resume-copier.desktop"; changed=1
fi

for src in "$DIR"/packaging/icons/hicolor/*/apps/resume-copier.*; do
    size="$(basename "$(dirname "$(dirname "$src")")")"
    dest="$DATA/icons/hicolor/$size/apps/$(basename "$src")"
    if ! cmp -s "$src" "$dest" 2>/dev/null; then
        mkdir -p "$(dirname "$dest")"; cp "$src" "$dest"; changed=1
    fi
done

if [ "$changed" = 1 ]; then
    command -v kbuildsycoca6 >/dev/null 2>&1 && kbuildsycoca6 >/dev/null 2>&1 || true
    echo "Resume Copier: installed launcher entry and icons under $DATA"
fi
