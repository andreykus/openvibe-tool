#!/bin/sh
# Install the desktop shell for the current user only: no root, no apt.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
target="$HOME/.local/opt/vibetool-desktop"
bin="$HOME/.local/bin"
entry="$HOME/.local/share/applications/vibetool-desktop.desktop"

if [ ! -f "$root/desktop/node_modules/electron/dist/electron" ]; then
    echo "error: desktop dependencies are missing; run: (cd desktop && npm install)" >&2
    exit 1
fi
(cd "$root/desktop" && npm run build >/dev/null)

rm -rf "$target"
mkdir -p "$target" "$bin" "$HOME/.local/share/applications"
cp "$root/desktop/dist/main.cjs" "$target/main.cjs"
cp "$root/desktop/package.runtime.json" "$target/package.json"
cp -R "$root/desktop/node_modules/electron/dist/." "$target/"

cat > "$bin/vibetool-desktop" <<LAUNCHER
#!/bin/sh
set -eu
exec "$target/electron" "$target" "\$@"
LAUNCHER
chmod 755 "$bin/vibetool-desktop"

cat > "$entry" <<DESKTOP
[Desktop Entry]
Type=Application
Name=VibeTool
Comment=Desktop window for the Ulanzi AU05 deck
Exec=$bin/vibetool-desktop %U
Icon=input-keyboard
Terminal=false
Categories=Utility;Settings;
StartupNotify=true
DESKTOP

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
fi
echo "Installed $target"
echo "Launcher: $bin/vibetool-desktop"
echo "Menu entry: $entry"
