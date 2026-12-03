# Contract: start-at-login entry

**Feature**: `008-desktop-shell`

**Path**: `$XDG_CONFIG_HOME/autostart/bushoff-ulanzi.desktop`
(default `~/.config/autostart/bushoff-ulanzi.desktop`)

**Mode**: `0644` (it contains no secrets).

## File content

```ini
[Desktop Entry]
Type=Application
Name=VibeTool
Comment=Start the Ulanzi Vibe Key desktop shell with the deck driver
Exec=/usr/bin/vibetool-desktop --hidden
Icon=vibetool
Terminal=false
NoDisplay=true
X-GNOME-Autostart-enabled=true
Categories=Utility;
```

## Rules

- Created only when the user enables "Start at login"; removed when the user disables it.
- The entry launches the shell, never `/usr/bin/vibetool` directly. The shell decides whether to
  stay in the tray or start the driver and exit when no tray is available.
- `Exec` is absolute and contains no user-controlled text.
- A foreign or malformed file at this path is not rewritten at launch; the user action that
  toggles autostart owns the replacement.
- The shell reconciles a missing entry with `autostart = true` by recreating it at startup.
- The entry must not appear in the application grid (`NoDisplay=true`).
