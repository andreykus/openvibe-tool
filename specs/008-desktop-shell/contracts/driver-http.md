# Contract: shell ↔ driver HTTP surface

**Feature**: `008-desktop-shell`

The shell is a read-only observer of the driver for its own status. All writes (configuration,
profile switching, voice test) are performed by the hosted UI through the same API, with the write
token obtained from `/api/state`.

## Endpoints used by the shell

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/state` | readiness, `active_profile`, `device`, `voice`, and the in-memory write token |
| `GET` | `/` | the hosted UI document |

Rules:

- Base URL is fixed to `http://127.0.0.1:8765/`; the shell never accepts a user-supplied URL.
- Requests are Host-only local requests; no external origin is allowed.
- The token from `/api/state` is kept in memory only and passed by the UI in
  `X-VibeTool-Token` for writes; it is never written to `desktop.json`, logs or the tray.
- A failed `GET /api/state` means `starting` for the first 10 seconds, then `offline`; the window
  shows a retry action instead of a blank page.
- The shell does not call `/api/config`, `/api/profile`, `/api/voice/*` itself; the hosted page
  does. This keeps a single code path for all writes.
- The shell never calls endpoints belonging to other services (OpenCode, PTY, voice backends).
