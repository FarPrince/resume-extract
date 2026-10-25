#!/bin/sh
# Runs Resume Copier directly from source, no install required.
# Also registers a per-user launcher entry + icons so the taskbar shows the app icon.
DIR="$(cd "$(dirname "$0")" && pwd)"
"$DIR/packaging/install-user-launcher.sh" || true
exec python3 "$DIR/src/main.py" "$@"
