# Quickstart: validate the desktop shell

**Feature**: `008-desktop-shell`

Prerequisites: Ubuntu 24.04/24.10 with GNOME, the AU05 receiver, the package built and installed.

```sh
cd /path/to/vibetool
./scripts/build-deb.sh
sudo apt install ./dist/vibetool_<version>_all.deb
systemctl --user status vibetool
```

## 1. First launch and single instance

```sh
vibetool-desktop &
vibetool-desktop      # second launch
```

Expected: one window with the existing UI (no address bar), the second command exits 0 and focuses
the first window; `pgrep -fc '/usr/bin/vibetool$'` stays 1.

Validate: change a binding, save, open `http://127.0.0.1:8765` in a browser — the same value is
shown within 2 s.

## 2. Close to tray, deck keeps working

1. Close the window with the title-bar button.
2. Check the tray entry exists and the driver is still running.
3. Press the deck keys / dictate.
4. Reopen from the tray.

Expected: window hides (not quit), deck works, state is intact.

## 3. No-tray behaviour

Start with the tray disabled (test hook or by removing the AppIndicator extension):

```sh
VIBETOOL_DESKTOP_DISABLE_TRAY=1 vibetool-desktop
```

Expected: no tray; closing the window exits the shell (`pgrep -f vibetool-desktop` is empty), the
driver keeps running, and launching the icon reopens the window.

## 4. Autostart

1. Enable "Запускать при входе" in the tray menu.
2. Check `~/.config/autostart/bushoff-ulanzi.desktop` contains
   `Exec=/usr/bin/vibetool-desktop --hidden`.
3. Log out and back in.
4. With a tray: the driver is running, the app is in the tray, no window steals focus.
5. Disable autostart and log in again: nothing starts until the user launches the app.

## 5. Driver lifecycle

```sh
systemctl --user stop vibetool
vibetool-desktop
systemctl --user is-active vibetool     # active
```

Then tray → "Остановить драйвер" → confirm: the driver stops, the window shows "connection lost"
with a retry/start action, and the shell stays usable. Tray → "Выход": the shell exits and the
driver state is unchanged.

## 6. Geometry

Resize and move the window, close and reopen. Expected: the same rectangle is restored. Disconnect
the monitor the window was on and reopen: the window is clamped into the visible screen.

## 7. Offline

Disable networking, launch the shell, change a binding, run a voice test.

Expected: no network error, no loading spinner tied to the internet; transcription stays local.

## 8. Other services are untouched

```sh
pgrep -af opencode | head
```

Quit the shell and verify the OpenCode service/PTY processes are unchanged. The shell must never
start, stop or restart them.
