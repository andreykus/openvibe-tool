# Feature Specification: Daemon Runtime & CLI

**Feature Branch**: `main` (pre-existing feature, migrated)

**Created**: 2026-12-02

**Status**: migrated

**Input**: Reverse-engineered from `vibetool/runtime.py`, `vibetool/__main__.py` and the runtime
tests (`tests/test_runtime_api.py::RuntimeTests`, `tests/test_workspace.py`).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Keep the deck connected (Priority: P1)

The daemon scans for the AU05 every 3 s, connects when present, and recovers when it is unplugged
and replugged.

**Why this priority**: nothing else works without a live connection.

**Independent Test**: runtime loop behavior with a stubbed `discover()`/`Device`; manual
plug/unplug.

**Acceptance Scenarios**:

1. **Given** no device selected and no config error, **When** the 3 s scan fires, **Then** the
   daemon discovers candidates and connects to the single match.
2. **Given** a connection error, **When** the loop catches `OSError`, **Then** it cancels held
   work, closes the device, stores the error and publishes `state_changed` only if the state
   changed.
3. **Given** a config error, **When** the loop scans, **Then** it does not attempt to connect (an
   invalid mapping must not drive hardware).
4. **Given** a refresh request (after save), **When** the loop ticks, **Then** it cancels, closes
   and forces an immediate rescan.

### User Story 2 - Route an edge to an action (Priority: P1)

A control edge resolves bindings for the active profile/layer/overlay, applies inheritance, and
runs the action.

**Why this priority**: this is the core dispatch path.

**Independent Test**: `Runtime` tests for momentary layer, cancel, simulation and macros.

**Acceptance Scenarios**:

1. **Given** a binding of type `inherit` on the current layer, **When** resolved, **Then** the
   nearest lower layer with a real action wins, and `inherit` at layer 0 becomes `none`.
2. **Given** an active momentary overlay, **When** bindings resolve, **Then** the top overlay layer
   wins for the held control.
3. **Given** an edge action (voice PTT, momentary layer, held shortcut), **When** resolved,
   **Then** only the `single` trigger is exposed so the gesture layer treats it as an edge.
4. **Given** a config error or an active preview lease, **When** a control edge arrives, **Then**
   the event is published but no action runs.
5. **Given** simulation mode, **When** an edge arrives, **Then** actions are executed against
   `FakeInput` and never against `/dev/uinput`.

### User Story 3 - Device status and lighting (Priority: P2)

Battery, online state and lighting are tracked; lighting changes are confirmed by device read-back.

**Why this priority**: visible feedback and a safe write path.

**Independent Test**: `test_presets_and_hardware_api_boundaries`, `test_lighting_needs_real_online_device_and_readback`.

**Acceptance Scenarios**:

1. **Given** a battery report, **When** received, **Then** it is stored with `updated_at` and
   published as a `device` event.
2. **Given** a lighting read-back matching a pending operation, **When** received, **Then** the
   operation is marked confirmed; if no read-back arrives within 5 s, it becomes `timeout`.
3. **Given** `online: false`, **When** received, **Then** running work is cancelled and cached
   battery/lighting are cleared.
4. **Given** a lighting change request, **When** the device is absent, offline, has no lighting
   read-back yet, or an operation is pending, **Then** the request is refused with an explanation.

### User Story 4 - Preview and cancel (Priority: P2)

Preview puts the daemon into a non-executing mode for N seconds; cancel stops everything.

**Why this priority**: configuration and troubleshooting safety.

**Independent Test**: `test_preview_suppresses_execution`, `test_cancel_clears_keys_pending_gestures_and_voice`.

**Acceptance Scenarios**:

1. **Given** a preview lease of N seconds (0–30), **When** set, **Then** pending work is cancelled,
   actions are suppressed, and the state reports `preview: true` until expiry.
2. **Given** a preview lease, **When** it expires during a tick, **Then** `state_changed` is
   published once.
3. **Given** cancel, **When** invoked, **Then** gestures reset, overlays clear, the runner cancels,
   and voice returns to idle.

### User Story 5 - Save without breaking a running session (Priority: P1)

Saving validates first, then reconfigures the live daemon.

**Why this priority**: a bad save must not leave the device in a half-configured state.

**Independent Test**: `test_failed_save_preserves_running_config`.

**Acceptance Scenarios**:

1. **Given** an invalid document, **When** saved, **Then** the running configuration is unchanged
   and the error is reported.
2. **Given** a valid document, **When** saved, **Then** the store persists it, follow selection is
   reset, work is cancelled, gesture timings are rebuilt from the new values, a device refresh is
   requested and `state_changed` is published.

### User Story 6 - Diagnose and run from the CLI (Priority: P2)

`vibetool --diagnose` prints host/device facts without touching state; the daemon runs the HTTP UI
in the foreground and exits cleanly on signals.

**Why this priority**: the first troubleshooting step for every issue report.

**Independent Test**: manual; `--diagnose` output compared with `lsusb`/`--simulate` run.

**Acceptance Scenarios**:

1. **Given** `--diagnose`, **When** run, **Then** it prints JSON with Python version, session type,
   discovered devices, `uinput` writability and availability of `parec`/`whisper-cli`, then exits
   without constructing a `Runtime`.
2. **Given** `--simulate`, **When** started, **Then** the banner shows the URL with
   "(simulation)" and no device is required.
3. **Given** a port already in use, **When** starting, **Then** the runtime is closed and the
   process exits 1 with "Cannot start local server".
4. **Given** SIGINT/SIGTERM, **When** received, **Then** the server shuts down once, in a separate
   thread, and `Runtime.close()` runs in `finally`.

### User Story 7 - Clean shutdown (Priority: P2)

Stopping releases keys, closes the device, the voice stack, the action runner and the GTK helper
within bounded time.

**Why this priority**: a stuck modifier or an orphan helper outlives the daemon.

**Independent Test**: `close()` behavior; manual `systemctl --user stop`.

**Acceptance Scenarios**:

1. **Given** running threads, **When** `close()` is called, **Then** it sets the stop event, joins
   the device loop (≤4 s) and the follow loop (≤2 s), then cancels and closes all collaborators.
2. **Given** a worker that does not stop, **When** joining times out, **Then** shutdown still
   proceeds to release keys.

### Edge Cases

- `control_event` with an unknown control raises `ValueError` (API returns 400).
- Rotation edges are synthesized as pulses only on press.
- `raw_event` publishes the raw signature before mapping it to a control.
- Status queries are only issued for a real, selected device.
- `capabilities()` reports `uinput_access`, `parec`, `whisper`, `fcitx5`, automatic paste and
  application focus honestly, including the "PATH check does not prove Flatpak" note.
- Simulation still observes windows for follow (it does not inject input).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The runtime MUST compose the config store, event bus, input backend, text helper,
  voice, action runner, gestures and device, and expose `start()`/`close()`.
- **FR-002**: The device loop MUST tick at ~10 ms, scan every 3 s, connect when possible, and never
  connect while the config is in error.
- **FR-003**: Device `OSError` MUST cancel work, close the device and record the error; repeated
  identical errors MUST NOT spam `state_changed`.
- **FR-004**: A refresh request MUST cancel, close and force an immediate rescan.
- **FR-005**: Binding resolution MUST apply momentary overlays, then inheritance downward, then
  collapse edge actions to the `single` trigger.
- **FR-006**: Control edges MUST be published even when suppressed (config error, preview, no
  device in non-simulated mode) and MUST NOT execute actions then.
- **FR-007**: Dispatch MUST route `momentary_layer` to overlays, PTT `voice` to start/stop, layer
  and profile to `switch()`, held shortcuts to `hold_shortcut()`, and everything else to the
  action runner.
- **FR-008**: `switch()` MUST reset gestures, clear overlays, update either the follow selection or
  the stored active profile/layer, and publish `state_changed`.
- **FR-009**: Battery, lighting and online reports MUST update status; `online: false` MUST cancel
  work and clear cached battery/lighting.
- **FR-010**: Lighting writes MUST require a selected, online device with a known lighting state
  and no pending operation; confirmation MUST come from a matching read-back within 5 s.
- **FR-011**: Preview MUST accept 0–30 s, cancel pending work, suppress execution and expire
  automatically.
- **FR-012**: Save MUST validate before mutating, then persist, reset follow selection, cancel
  work, rebuild gesture timings and request a device refresh.
- **FR-013**: `state()` MUST expose simulate, device status, candidates, selection, config error,
  follow status, preview flag, last raw signature and voice snapshot.
- **FR-014**: `capabilities()` MUST report session type, `uinput` access, `parec`, whisper,
  fcitx5/vinput presence, automatic paste and application focus.
- **FR-015**: The CLI MUST support `--version`, `--simulate`, `--config`, `--port` and
  `--diagnose`; `--diagnose` MUST be read-only and must not start the runtime.
- **FR-016**: The CLI MUST install SIGINT/SIGTERM handlers that shut down the server once and
  always call `Runtime.close()`.
- **FR-017**: `close()` MUST join loops with timeouts, then cancel, close device, voice, runner and
  helper in that order.

### Key Entities

- **Runtime**: store, bus, backend, helper, voice, runner, gestures, device, two threads, status.
- **Selection**: `(profile, layer)` from `follow_selection` or the stored active pair.
- **Status**: `connected`, `error`, `battery`, `online`, `lighting`, `light_operation`.
- **Preview lease**: absolute monotonic deadline.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A failed save leaves the running configuration byte-identical (tested).
- **SC-002**: Preview suppression and cancel completion are observable in tests (tested).
- **SC-003**: Momentary layer release restores the original binding (tested).
- **SC-004**: Macro cancellation stops remaining steps (tested).
- **SC-005**: Slow subscribers cannot grow the bus queue (tested).
- **SC-006**: Lighting requires online + read-back + no pending operation (tested).
- **SC-007**: `--diagnose` exits without starting threads or opening descriptors (manual).
- **SC-008**: Shutdown completes within ~6 s even with an unresponsive worker.

## Assumptions

- One runtime per process; no multi-device operation.
- The device loop is the only place that talks to `Device`; the HTTP layer goes through runtime
  methods.
- Simulation is a first-class mode used by the UI smoke test and by `--simulate`.
- The GTK helper is optional at runtime; its absence degrades text delivery only.
- A 3 s rescan is a product choice balancing hot-plug latency and sysfs churn.
