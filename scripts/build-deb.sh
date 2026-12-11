#!/bin/sh
set -eu
task_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$task_root"
version=$(/usr/bin/python3 -c 'from vibetool import __version__; print(__version__)')
arch=amd64
task_stage=$(mktemp -d)
trap 'rm -rf "$task_stage"' EXIT HUP INT TERM
mkdir -p "$task_stage/DEBIAN" "$task_stage/usr/lib/vibetool" "$task_stage/opt/vibetool-desktop" \
    "$task_stage/usr/bin" "$task_stage/usr/lib/systemd/user" \
    "$task_stage/usr/share/applications" "$task_stage/usr/share/icons/hicolor/scalable/apps" "$task_stage/etc/xdg/autostart" \
    "$task_stage/lib/udev/rules.d" "$task_stage/usr/lib/modules-load.d" \
    "$task_stage/usr/share/doc/vibetool"
# Copy only source assets, never caches, environment files or local configs.
mkdir -p "$task_stage/usr/lib/vibetool/vibetool" "$task_stage/usr/lib/vibetool/web"
cp vibetool/*.py "$task_stage/usr/lib/vibetool/vibetool/"
cp web/*.html web/*.css web/*.js web/*.mjs "$task_stage/usr/lib/vibetool/web/"
cp -R web/assets "$task_stage/usr/lib/vibetool/web/"
# Locale catalogs are shared by the daemon and the browser.
if [ ! -d locales ] || [ ! -f locales/ru.json ]; then
    echo "error: locales/ is missing or incomplete; refusing to build" >&2
    exit 1
fi
mkdir -p "$task_stage/usr/lib/vibetool/helpers"
install -m 755 scripts/opencode-ctl.py "$task_stage/usr/lib/vibetool/helpers/opencode-ctl"
install -m 755 scripts/gigaam_worker.py "$task_stage/usr/lib/vibetool/helpers/gigaam-worker"
# The OpenCode Desktop composer pill; installed into the user's config on request.
mkdir -p "$task_stage/usr/lib/vibetool/contrib"
cp -R contrib/opencode-vibetool-voice "$task_stage/usr/lib/vibetool/contrib/"
mkdir -p "$task_stage/usr/lib/vibetool/locales"
cp locales/zh.json locales/en.json locales/ru.json "$task_stage/usr/lib/vibetool/locales/"
for program in vibetool vibetool-session vibetool-open vibetool-vinput vibetool-vinput-gui vibetool-voice vibetool-codex vibetool-claude vibetool-opencode vibetool-opencode-desktop; do
    install -m 755 "packaging/$program" "$task_stage/usr/bin/$program"
done
install -m 644 packaging/vibetool.service "$task_stage/usr/lib/systemd/user/"
install -m 644 packaging/vibetool.desktop packaging/vibetool-codex.desktop packaging/vibetool-claude.desktop packaging/vibetool-opencode.desktop packaging/vibetool-opencode-desktop.desktop "$task_stage/usr/share/applications/"
install -m 644 packaging/vibetool-autostart.desktop "$task_stage/etc/xdg/autostart/"
install -m 644 packaging/70-vibetool.rules "$task_stage/lib/udev/rules.d/"
install -m 644 packaging/vibetool.conf "$task_stage/usr/lib/modules-load.d/"
install -m 644 packaging/vibetool.svg "$task_stage/usr/share/icons/hicolor/scalable/apps/vibetool.svg"
if [ ! -f desktop/dist/main.cjs ] || [ ! -x desktop/node_modules/electron/dist/electron ]; then
    echo "error: build the desktop shell first: (cd desktop && npm install && npm run build)" >&2
    exit 1
fi
cp desktop/dist/main.cjs "$task_stage/opt/vibetool-desktop/main.cjs"
cp desktop/dist/preload.cjs "$task_stage/opt/vibetool-desktop/preload.cjs"
cp desktop/package.runtime.json "$task_stage/opt/vibetool-desktop/package.json"
cp -R desktop/node_modules/electron/dist/. "$task_stage/opt/vibetool-desktop/"
chmod 4755 "$task_stage/opt/vibetool-desktop/chrome-sandbox"
install -m 755 packaging/vibetool-desktop "$task_stage/usr/bin/vibetool-desktop"
install -m 644 packaging/vibetool-desktop.desktop "$task_stage/usr/share/applications/"
install -m 755 packaging/postinst "$task_stage/DEBIAN/postinst"
cp README.md THIRD_PARTY.md "$task_stage/usr/share/doc/vibetool/"
install -D -m 644 docs/images/workbench.png "$task_stage/usr/share/doc/vibetool/docs/images/workbench.png"
install -D -m 644 docs/installation.md "$task_stage/usr/share/doc/vibetool/docs/installation.md"
install -D -m 644 docs/advanced-setup.md "$task_stage/usr/share/doc/vibetool/docs/advanced-setup.md"
install -D -m 644 docs/fcitx5-vinput.md "$task_stage/usr/share/doc/vibetool/docs/fcitx5-vinput.md"
install -D -m 644 docs/auto-follow.md "$task_stage/usr/share/doc/vibetool/docs/auto-follow.md"
install -D -m 644 docs/call-recording.md "$task_stage/usr/share/doc/vibetool/docs/call-recording.md"
install -m 644 LICENSE "$task_stage/usr/share/doc/vibetool/copyright"
cat > "$task_stage/DEBIAN/control" <<EOF
Package: vibetool
Version: $version
Conflicts: vibekey, openvibe-tool
Replaces: vibekey, openvibe-tool
Section: utils
Priority: optional
Architecture: $arch
Maintainer: VibeTool contributors <vibetool@localhost>
Depends: python3 (>= 3.8), python3-gi, gir1.2-gtk-3.0, libgtk-3-bin, x11-utils, xdg-utils, udev, systemd, kmod, adduser, libnss3, libgbm1, libasound2 | libasound2t64, libxss1, libxtst6, libatk-bridge2.0-0, libatk1.0-0, libcups2, libdrm2, libxkbcommon0, libxcomposite1, libxdamage1, libxrandr2, libpango-1.0-0, libcairo2
Recommends: pulseaudio-utils, wmctrl, gnome-terminal
Description: Ulanzi AU05 userspace driver and local configuration UI
 Python HID and uinput driver, browser configuration interface, gestures,
 profiles, macros and optional speech transcription.
EOF
mkdir -p dist
dpkg-deb --root-owner-group --build "$task_stage" "dist/vibetool_${version}_${arch}.deb"

