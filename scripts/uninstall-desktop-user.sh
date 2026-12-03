#!/bin/sh
set -eu
rm -rf "$HOME/.local/opt/vibetool-desktop"
rm -f "$HOME/.local/bin/vibetool-desktop"
rm -f "$HOME/.local/share/applications/vibetool-desktop.desktop"
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
fi
echo "Removed the per-user desktop shell"
