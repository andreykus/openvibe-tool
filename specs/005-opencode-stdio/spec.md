# Feature Specification: OpenCode stdio Bridge

**Feature Branch**: `main` | **Created**: 2026-12-03 | **Status**: Draft

**Input**: "а через stdin и out разве нельзя" — integrate OpenCode actions without a network port.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Run an action without stealing focus (Priority: P1)

A user binds a control to an OpenCode command (new session, compact, model list). The daemon starts a
local helper, passes a JSON request on its standard input, and reads a JSON reply from its standard
output. No window focus is required.

**Why this priority**: keystroke emulation depends on the focused window; a stdio action works even
when the terminal is not focused.

**Independent Test**: a stub helper echoes the request; the action completes and reports success.

**Acceptance Scenarios**:

1. **Given** an action of type `exec`, **When** it runs, **Then** the configured command receives a
   JSON document on stdin and the action succeeds when the exit code is 0.
2. **Given** a helper that exits non-zero, **When** the action runs, **Then** the UI receives a
   generic failure (type only), never the payload or stdout.
3. **Given** a helper that exceeds its timeout, **When** the timeout passes, **Then** the process is
   killed and the action fails.
4. **Given** a helper that writes more than 64 KiB to stdout, **When** it finishes, **Then** the
   action fails instead of buffering unbounded output.
5. **Given** simulation mode, **When** the action runs, **Then** nothing is spawned.

### User Story 2 - Drive OpenCode through its own API (Priority: P2)

The shipped helper `vibetool-opencode-ctl` maps simple operations (`session.new`, `session.compact`,
`session.list`) onto the running OpenCode server and prints a JSON result.

**Why this priority**: this is the payoff for the deck: commands that do not depend on keystrokes.

**Independent Test**: the helper is exercised against a fake `opencode` binary that echoes its
arguments; the operation mapping is asserted.

**Acceptance Scenarios**:

1. **Given** `{"op":"session.new"}` on stdin, **When** the helper runs, **Then** it invokes the
   OpenCode CLI with the new-session operation and prints `{"ok":true,...}`.
2. **Given** an unknown operation, **When** the helper runs, **Then** it prints `{"ok":false,"error":"unknown operation"}`
   and exits non-zero.
3. **Given** the OpenCode CLI is missing, **When** the helper runs, **Then** it prints a structured
   error and exits non-zero.
4. **Given** `{"op":"session.compact"}` without an id, **When** the helper runs, **Then** it targets
   the most recently updated session, because the deck cannot know which tab is focused.
5. **Given** a user service PATH without `~/.opencode/bin`, **When** the helper runs, **Then** it
   still finds the CLI installed there.
6. **Given** `{"op":"session.new-ui"}`, **When** the helper runs, **Then** it resolves the project the
   desktop window is on (falling back to the newest session's directory) and opens
   `opencode://new-session?directory=<folder>` with `xdg-open`, which the running app turns into a
   new draft tab.

### Edge Cases

- The payload is optional; an empty payload is sent as `{}`.
- Arguments are passed as a list; no shell interpolation.
- stderr is discarded; only stdout is parsed, and it is never echoed to the UI.
- The action must not block the input thread (it runs in the action worker).
- A helper that prints non-JSON is treated as a failure.

## Requirements *(mandatory)*

- **FR-001**: The configuration MUST accept an action `exec` with `argv` (non-empty list, ≤128
  entries), optional `payload` (string ≤64 KiB) and `timeout_s` (1–30, default 5).
- **FR-002**: The runner MUST execute the command without a shell, pass the payload on stdin and
  capture stdout, killing the process after `timeout_s`.
- **FR-003**: The runner MUST reject stdout larger than 64 KiB and MUST NOT publish payload or output
  content.
- **FR-004**: Failures MUST be reported as a generic `Action failed (<type>)` event.
- **FR-005**: Simulation MUST NOT spawn the process.
- **FR-006**: The helper `scripts/opencode-ctl.py` MUST read one JSON object from stdin and write one
  JSON object to stdout.
- **FR-007**: The helper MUST support `session.new`, `session.compact` and `session.list`, delegating
  to the OpenCode CLI, and MUST return `{"ok":false,"error":...}` for unknown ops or missing tool.
- **FR-007a**: `session.compact` without an `id` MUST target the most recently updated session.
- **FR-007b**: `session.compact` MUST send an empty JSON object as its body; the endpoint rejects an
  empty body with HTTP 400.
- **FR-007c**: The helper MUST locate `opencode` even when the service PATH lacks `~/.opencode/bin`.
- **FR-007d**: The helper MUST support `session.new-ui`: resolve the directory from an explicit
  `directory` field, else the project with the newest `time.active` from `/api/project`, else the
  newest session's `location.directory`, and open
  `opencode://new-session?directory=<percent-encoded>` through `xdg-open` (falling back to `gio
  open`). The deep link is layout-independent and opens a draft tab in the already running app.
- **FR-007e**: `session.new-ui` MUST reject a missing or non-absolute directory and MUST exit
  non-zero with `{"ok":false,...}` when neither opener succeeds.
- **FR-008**: All user-visible strings MUST exist in `zh`, `en`, `ru` catalogs.

## Success Criteria *(mandatory)*

- **SC-001**: A stub helper round-trips a payload; tests assert argv, stdin and success.
- **SC-002**: Non-zero exit, timeout, oversized output and non-JSON output each fail without leaking
  content.
- **SC-003**: The helper maps the three operations to the expected CLI argv (fake binary test).
- **SC-004**: No new runtime dependency; the helper uses stdlib only.

## Assumptions

- The OpenCode server exposes operations through `opencode api`; the exact operation identifiers may
  differ between versions and are resolved by the helper (documented in its README section).
- A stdio call costs ~100–300 ms; acceptable for occasional commands, not for every knob detent.
- The deck cannot show OpenCode status (AU05 has no screen); the bridge is action-only.
