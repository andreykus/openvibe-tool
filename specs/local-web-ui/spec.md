# Feature Specification: Local Web Configuration UI

**Feature Branch**: `main` (pre-existing feature, migrated)

**Created**: 2026-12-02

**Status**: migrated

**Input**: Reverse-engineered from `vibetool/server.py`, `web/` (index.html, app.js, model.mjs,
editors.mjs, scenes.mjs, follow.mjs, i18n.mjs, css) and tests `test_runtime_api.py`,
`test_website.py`, `browser-smoke.mjs`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Configure the deck in a browser (Priority: P1)

A user opens `http://127.0.0.1:8765`, sees the device matrix, clicks a control, assigns an
action, and saves. No installation, no separate app.

**Why this priority**: the UI is the only way to configure bindings without hand-editing JSON.

**Independent Test**: `APITests.test_state_and_ui`, `test_save_export_import`, and the browser
smoke test.

**Acceptance Scenarios**:

1. **Given** a running daemon, **When** the browser requests `/`, **Then** `index.html` is served
   with `Content-Security-Policy` allowing only same-origin scripts and styles.
2. **Given** the workspace page, **When** the state is loaded, **Then** the matrix renders six
   controls, the active profile/layer, presets, battery and device status.
3. **Given** an edited binding, **When** the user saves, **Then** the client PUTs the full config
   and the daemon validates and persists it.
4. **Given** an invalid value, **When** the user tries to save, **Then** the client rejects it
   before sending, and the daemon would reject it too.

### User Story 2 - Live device feedback (Priority: P1)

Pressing keys updates the UI immediately: last raw signature, gesture, voice state, confirmation
of lighting changes.

**Why this priority**: without feedback, binding mistakes are invisible.

**Independent Test**: `test_sse_delivers_event`, `test_slow_subscriber_is_bounded`, browser smoke.

**Acceptance Scenarios**:

1. **Given** an open page, **When** it subscribes to `/api/events`, **Then** it receives an SSE
   stream with `id:` per event, heartbeats every second, and `retry: 2000`.
2. **Given** a slow or stalled client, **When** events accumulate, **Then** the daemon drops the
   oldest instead of growing memory (queue of 128).
3. **Given** a voice recording, **When** state changes to `recording`/`transcribing`/`ready`,
   **Then** the UI reflects it and offers insert/cancel.

### User Story 3 - The API is not reachable from the web (Priority: P1)

Only the local page can read and write; a malicious site cannot drive the deck.

**Why this priority**: the server can spawn shell commands and type keystrokes.

**Independent Test**: `test_host_origin_token`, `test_path_traversal`.

**Acceptance Scenarios**:

1. **Given** a request with a foreign `Host` header, **When** handled, **Then** 403 `Invalid Host`.
2. **Given** a foreign `Origin` or `Sec-Fetch-Site: cross-site`, **When** handled, **Then** 403.
3. **Given** a write without the `X-VibeTool-Token` returned by `/api/state`, **When** handled,
   **Then** 403 `Missing write token` (constant-time comparison).
4. **Given** a request for `/../config.py`, **When** resolved, **Then** 404 — static files are
   confined to `web/`.
5. **Given** a chunked body, a non-JSON content type, or a body over 1 MiB, **When** handled,
   **Then** 400 and the connection is closed.

### User Story 4 - Hardware controls from the UI (Priority: P2)

The page can request device status, change lighting with read-back confirmation, start a preview
window, cancel actions, open a CLI terminal, and (in simulation) inject control events.

**Why this priority**: it turns the UI into a diagnostic console.

**Independent Test**: `test_presets_and_hardware_api_boundaries`,
`test_window_listing_and_cli_launcher_are_bounded`, `test_preview_and_simulation`.

**Acceptance Scenarios**:

1. **Given** a connected, awake device, **When** lighting is applied, **Then** the command is
   queued and the UI shows `pending` until the device read-back matches, or `timeout` after 5 s.
2. **Given** simulation mode, **When** hardware endpoints are called, **Then** they return 400
   with an explanatory message instead of pretending to work.
3. **Given** preview mode with N seconds, **When** a control is pressed, **Then** the gesture is
   published but no action runs; the lease expires automatically.
4. **Given** `/api/windows` on a non-X11 session, **When** called, **Then** 400 with a localized
   message rather than a crash.

### User Story 5 - Bilingual interface (Priority: P3)

Every string is available in Chinese and English; the choice is a browser preference and does not
touch the configuration.

**Why this priority**: the project's primary audience reads Chinese; English keeps it usable
elsewhere.

**Independent Test**: `web/i18n.mjs` coverage used by `app.js`/`editors.mjs`; asserted indirectly
by the browser smoke test.

**Acceptance Scenarios**:

1. **Given** a page in either language, **When** rendered, **Then** all labels come from
   `i18n.mjs` — no hard-coded Chinese inside `app.js`/`editors.mjs`.
2. **Given** a language switch, **When** applied, **Then** the draft config is unchanged (the
   preference lives in the browser, not the file).

### Edge Cases

- `GET /api/unknown` → 404 JSON; unknown `POST` path → 404 after the token check.
- An exception inside a handler must not leak a traceback or a filesystem path.
- `BrokenPipe`/`ConnectionReset`/socket timeout close the connection quietly.
- SSE clients are unsubscribed in `finally`, even when the daemon stops mid-stream.
- `/api/state` includes the write token; it is never logged.
- MIME types come from `mimetypes`; unknown types fall back to `application/octet-stream`.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The server MUST bind `127.0.0.1` only (port 8765 by default, configurable via CLI).
- **FR-002**: Every response MUST carry `Cache-Control: no-store`, `X-Content-Type-Options:
  nosniff`, `X-Frame-Options: DENY` and a restrictive CSP.
- **FR-003**: Requests MUST be rejected with 403 unless `Host` is `127.0.0.1:<port>` or
  `localhost:<port>`; if present, `Origin` MUST match, and `Sec-Fetch-Site: cross-site` MUST be
  refused.
- **FR-004**: Writes (`PUT`/`POST`) MUST require `X-VibeTool-Token` equal to the per-process token,
  compared in constant time.
- **FR-005**: Request bodies MUST be JSON objects, not chunked, with `Content-Length` 0–1 MiB and
  a 5 s read timeout.
- **FR-006**: The API MUST expose reads: `/api/state`, `/api/config`, `/api/presets`,
  `/api/applications`, `/api/windows`, `/api/capabilities`, `/api/events`.
- **FR-007**: The API MUST expose writes: `/api/config` (PUT), `/api/preview`, `/api/cancel`,
  `/api/device/status`, `/api/device/lighting`, `/api/device/refresh`, `/api/voice/test`,
  `/api/cli/launch`, and `/api/simulate` (simulation only).
- **FR-008**: Static files MUST be served only from `web/`, with directory traversal refused and
  `index.html` for `/`.
- **FR-009**: `/api/events` MUST be a Server-Sent Events stream with event ids, one-second
  heartbeats, `retry: 2000`, and unsubscribe on disconnect.
- **FR-010**: Handler errors MUST be mapped to 400 (validation), 500 (OS errors without detail),
  or connection close (client gone) — never a stack trace.
- **FR-011**: The server MUST NOT log requests, bodies, query strings or headers (`log_message` is
  a no-op).
- **FR-012**: Hardware writes MUST be refused with a clear message when simulating, when the
  device is absent, or when the device has not reported `online` and its current lighting.
- **FR-013**: Lighting changes MUST be confirmed by device read-back within 5 s or reported as a
  timeout.
- **FR-014**: Preview MUST accept 0–30 seconds, cancel pending work, and suppress action
  execution until it expires.
- **FR-015**: `/api/cli/launch` MUST be refused in simulation and MUST accept only known tools.
- **FR-016**: The client MUST validate edits against `web/model.mjs` before PUT and MUST surface
  daemon errors in a visible notice.
- **FR-017**: All user-visible strings MUST come from `web/i18n.mjs` with `zh` and `en` entries.

### Key Entities

- **State payload**: `simulate`, `device` (connected/error/battery/online/lighting),
  `devices`, `selected`, `config_error`, `active_profile`, `active_layer`, `auto_follow`,
  `preview`, `last_raw`, `voice`, plus `token`.
- **SSE event**: `{id, time, type, ...}` for types `raw`, `control`, `gesture`, `state_changed`,
  `voice`, `device`, `notice`, `error`, `simulated_action`.
- **Capabilities payload**: feature availability (auto-follow, uinput access, `parec`, whisper,
  automatic paste, application focus, session type, hardware write policy).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A foreign `Host`, foreign `Origin`, or cross-site fetch receives 403 in tests.
- **SC-002**: A write without the token receives 403; a write with it succeeds.
- **SC-003**: `/../` traversal and absolute-path tricks return 404 (tested).
- **SC-004**: SSE delivers an event to a connected client within one heartbeat interval (tested).
- **SC-005**: A stalled subscriber cannot grow the queue beyond 128 events (tested).
- **SC-006**: Hardware endpoints return 400 in simulation and never queue commands (tested).
- **SC-007**: Save → reload returns an identical configuration through the API (tested).
- **SC-008**: The browser smoke test drives the real page against a simulated daemon and reports
  zero console errors.

## Assumptions

- Only a local browser is a client; there is no authentication beyond the per-process token and
  host/origin checks.
- The page is served from the same origin as the API, so CORS is unnecessary (and refused).
- `ThreadingHTTPServer` with daemon threads is sufficient; no ASGI/WSGI framework per Principle I.
- The browser smoke test needs Chrome installed and is optional in CI (not part of `check.yml`).
- Chinese is the default UI language; the English catalog is complete but not independently
  reviewed.
