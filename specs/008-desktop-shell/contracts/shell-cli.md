# Contract: `vibetool-desktop` command line

**Feature**: `008-desktop-shell`

## Invocation

```text
vibetool-desktop [--hidden] [--open] [--version] [--help]
```

| Flag | Behaviour |
|------|-----------|
| none | Show and focus the window; start the driver if it is not running |
| `--hidden` | Do not show the window; require a tray. If no tray exists, start the driver and exit 0 |
| `--open` | Force the window to show even when another instance is running (activates the primary) |
| `--version` | Print the package version and exit 0 |
| `--help` | Print usage and exit 0 |

Unknown flags exit 2 with a usage line on stderr.

## Single instance

- Application id: `ru.bushoff.VibeTool`.
- The first launch becomes primary and owns the window.
- Any later launch (including `--open` and `--hidden`) forwards activation to the primary and exits
  0; it never starts a second window, driver or tray.
- `--hidden` on an already-running visible instance must not hide the visible window; it only
  ensures the driver is running.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | Normal exit, activation forwarded, or `--help`/`--version` |
| 2 | Invalid arguments |
| 3 | The driver could not be started and the window is not usable |
| 4 | No display server available (headless invocation) |

## Environment

- Uses `DISPLAY`/`WAYLAND_DISPLAY`, `XDG_RUNTIME_DIR`, `DBUS_SESSION_BUS_ADDRESS` from the session.
- `VIBETOOL_DESKTOP_DISABLE_TRAY=1` is a test-only hook that forces the no-tray path.
- Never requires network access.
- Never reads or writes deck configuration directly; all state comes from the local HTTP API.
