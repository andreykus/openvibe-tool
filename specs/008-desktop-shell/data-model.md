# Data Model: Desktop application shell

**Feature**: `008-desktop-shell` | **Date**: 2026-12-03

The shell owns presentation state only. Deck configuration, profiles and bindings remain in
`~/.config/vibetool/config.json` and are never duplicated here.

## DesktopSettings

Stored at `~/.config/vibetool/desktop.json`, mode `0600`, atomic write (temp → fsync → replace),
same discipline as the main config.

| Field | Type | Rules | Default |
|-------|------|-------|---------|
| `version` | integer | must be `1` on load; missing/invalid resets to defaults | `1` |
| `window.x` | integer | may be negative; clamped so at least 80 px of the window stays visible on a monitor | `null` (centered) |
| `window.y` | integer | same clamping rule | `null` (centered) |
| `window.width` | integer | `800..10000` | `1100` |
| `window.height` | integer | `600..10000` | `820` |
| `window.maximized` | boolean | exact `true`/`false` | `false` |
| `autostart` | boolean | exact `true`/`false`; mirrors the autostart entry | `false` |

Validation rules:

- Unknown top-level or `window` keys are rejected on load; the file falls back to defaults and the
  error is exposed to the window status instead of crashing.
- Numbers must be real integers (`bool` is not accepted as an integer).
- A saved rectangle on a disconnected monitor is clamped into the nearest visible monitor at
  startup; the stored file is rewritten only after the user moves or resizes the window.
- `autostart = true` without the matching XDG entry is reconciled on startup (entry recreated);
  `autostart = false` with a stale entry is removed.

State transitions:

```text
launch → load settings → ensure driver → show window (or hidden when --hidden)
close (tray available) → hide window; settings unchanged
close (no tray) → exit shell; driver unchanged
quit → exit shell; driver unchanged
toggle autostart → write/remove XDG entry and set settings.autostart
```

## ShellInstance

| Field | Type | Meaning |
|-------|------|---------|
| `application_id` | string | `ru.bushoff.VibeTool`; makes GApplication single-instance |
| `hidden_at_start` | boolean | true when launched with `--hidden` from autostart |
| `window_visible` | boolean | current visibility |
| `tray_available` | boolean | an indicator was created successfully |
| `exit_reason` | enum | `quit`, `no-tray-close`, `driver-failed`, `signal` |

Rules:

- Exactly one primary instance per user session; a second launch only activates it.
- `hidden_at_start` requires `tray_available`; otherwise the shell starts the driver and exits
  without showing a window (autostart without tray), as decided in Q3.
- On `signal` (session logout), the shell exits without touching the driver.

## DriverConnection

| Field | Type | Meaning |
|-------|------|---------|
| `base_url` | string | always `http://127.0.0.1:8765/`; not user-editable |
| `state` | enum | `starting`, `online`, `degraded`, `offline` |
| `profile` | string or null | active profile from `/api/state` |
| `device_connected` | boolean or null | from `/api/state` |
| `last_error` | string or null | actionable message shown in the window/tray |

Rules:

- The write token is fetched from `/api/state` in memory only; it is never written to
  `desktop.json` or logs.
- `starting` → `online` when `/api/state` answers; failure after the startup window → `offline`
  with a retry action.
- The shell never starts or stops services other than the VibeTool driver.

## AutostartEntry

Managed file: `~/.config/autostart/bushoff-ulanzi.desktop`.

| Field | Value |
|-------|-------|
| `Type` | `Application` |
| `Name` | `VibeTool` |
| `Exec` | `/usr/bin/vibetool-desktop --hidden` |
| `Icon` | `vibetool` |
| `X-GNOME-Autostart-enabled` | `true` |
| `NoDisplay` | `true` |

Rules:

- Created only when the user enables "Start at login"; removed when disabled.
- The file is validated on startup; a malformed or foreign file at that path is replaced only when
  the user toggles the setting, never silently rewritten at launch.
- The entry never starts the driver directly; the shell decides between tray-hidden and
  driver-only behaviour based on tray availability.

## TrayState

| Field | Type | Source |
|-------|------|--------|
| `driver` | `running` / `stopped` | DriverConnection |
| `device` | `connected` / `disconnected` | `/api/state` |
| `profile` | string | `/api/state` |
| `voice` | `idle` / `recording` / `transcribing` / `ready` / `error` | `/api/voice` |

The tray shows a compact summary and the actions defined in
[contracts/tray-menu.md](./contracts/tray-menu.md). Status refreshes at most once per second and
stops when the tray is unavailable.
