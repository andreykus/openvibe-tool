# Contract: `desktop.json` (shell settings)

**Feature**: `008-desktop-shell`

**Path**: `$XDG_CONFIG_HOME/vibetool/desktop.json` (default `~/.config/vibetool/desktop.json`)

**Mode**: `0600`. Atomic write: temp file in the same directory → `fsync` → `os.replace`.

## Schema

```json
{
  "version": 1,
  "window": {
    "x": 120,
    "y": 80,
    "width": 1100,
    "height": 820,
    "maximized": false
  },
  "autostart": false
}
```

## Rules

- `version` is required and must be integer `1`; any other value rejects the file.
- `window.x`/`window.y` are integers or `null`; `null` means "let the window manager place it".
- `window.width` is `800..10000`; `window.height` is `600..10000`.
- `window.maximized` and `autostart` are strict booleans (`0`/`1` are rejected).
- Unknown keys at root or inside `window` reject the file.
- On rejection: keep the last valid in-memory defaults, show the validation error in the window
  status, and do not rewrite the file until the user changes something.
- The saved rectangle is clamped into the visible monitor area at startup; the clamp result is not
  persisted until the next geometry change.

## Ownership

- The shell is the only writer.
- The deck configuration (`config.json`) is read and written through the HTTP API only; the shell
  never edits it directly.
- The write token from `/api/state` is held in memory and never stored in this file.
