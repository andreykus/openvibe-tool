# Feature Specification: AU05 Protocol & Device Pipeline

**Feature Branch**: `main` (pre-existing feature, migrated)

**Created**: 2026-12-02

**Status**: migrated

**Input**: Reverse-engineered from `vibetool/protocol.py`, `vibetool/device.py`,
`vibetool/events.py`, `vibetool/gestures.py` and their tests. No original specification
existed; behavior and acceptance criteria below are derived from code and test assertions.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Attach the deck and receive input (Priority: P1)

A user plugs the Ulanzi Vibe Key AU05. The daemon finds it by USB identity, opens both HID
interfaces, takes exclusive ownership of the sibling input devices, and starts reporting
key edges. If anything fails midway, nothing stays grabbed.

**Why this priority**: without discovery and an exclusive grab, no other feature can work;
a half-acquired grab would leak keystrokes to the session.

**Independent Test**: run `vibetool --diagnose` with a device attached and with none attached;
`Device.connect()` against the recorded candidates covers rollback and ambiguity.

**Acceptance Scenarios**:

1. **Given** a single AU05 with hidraw interfaces `02` and `03`, **When** the daemon
   connects, **Then** interface `02` is opened read-only, `03` read-write, both kept open,
   and every `/dev/input/event*` sibling is opened and grabbed with `EVIOCGRAB`.
2. **Given** two matching devices and no `serial`/`usb_path` filter, **When** the daemon
   connects, **Then** it raises `Multiple AU05 devices found` and grabs nothing.
3. **Given** a device whose third grab fails, **When** connect fails, **Then** every already
   opened file descriptor is closed, every successful grab is released, and `selected` is
   `None`.
4. **Given** an AU05 with no evdev siblings, **When** the daemon connects, **Then** it
   refuses to start ("refusing ungrabbed actions") instead of running blind.

### User Story 2 - Decode standard HID reports into control edges (Priority: P1)

The default reporting path is standard HID: keyboard reports (id 3), consumer reports (id 1)
and mouse/wheel reports (id 2). Decoding must produce at most one press edge per physical
press, regardless of modifier setup/teardown reports the firmware interleaves.

**Why this priority**: every bound key, knob click and wheel tick originates here.

**Independent Test**: replay `tests/fixtures/au05-standard-session.json` through
`StandardDecoder` and compare press counts and ordering.

**Acceptance Scenarios**:

1. **Given** a keyboard report with modifiers only, **When** it is fed, **Then** no edge is
   emitted and the held chord is unchanged.
2. **Given** a press whose non-modifier keys change, **When** the release ordering differs,
   **Then** the original chord keeps its single press and a different key set produces a new
   signature (no double action).
3. **Given** a consumer report with usage `0x00e9`, **When** fed, **Then** signature
   `consumer:00e9` is emitted once until usage changes or clears.
4. **Given** a wheel delta of `-2`, **When** fed, **Then** two `wheel:-` pulses are emitted,
   each `pulse=True`, and no held state is kept.
5. **Given** a session with four controls, four clockwise and five counter-clockwise
   detents, **When** replayed, **Then** press counts equal the fixture's
   `expected_press_counts` and nothing remains held.

### User Story 3 - Interpret gestures deterministically (Priority: P1)

Raw edges become single, double and hold actions with fixed windows, and pulse controls
never become held actions. Wheel pulses are quiet-window coalesced: the burst from one
encoder detent fires once, and the window is `gestures.pulse_ms` (default 80 ms). Edge actions (momentary layer, push-to-talk voice, hold
shortcuts) fire on press and finish on release.

**Why this priority**: it defines what a user's press does; wrong timing feels like a broken
device.

**Independent Test**: `GestureTests` drives `Gestures` with a fake clock.

**Acceptance Scenarios**:

1. **Given** a binding with no double/hold, **When** pressed, **Then** single fires
   immediately.
2. **Given** a binding with double, **When** two presses occur within 250 ms, **Then**
   double fires; a lone press resolves to single only after the window expires.
3. **Given** a binding with hold, **When** held past 500 ms, **Then** hold fires once and a
   pending click is cancelled.
4. **Given** a `momentary_layer`, `voice` push-to-talk or `shortcut` in `hold` mode,
   **When** pressed, **Then** action starts on press and ends on release; a reset releases
   every such control.
5. **Given** a knob rotation burst (one detent arrives as ~3 wheel pulses within 200 ms),
   **When** processed, **Then** the burst fires one single action after the line goes quiet,
   so one turn advances one step, and never enters held state.

### User Story 4 - Read vendor-channel control events (Priority: P2)

On the vendor channel (`0x55` + TEA blocks), control events carry the physical control and a
pulse flag. The daemon exposes them only when configured for vendor input mode, and only for
presses or non-pulse events.

**Why this priority**: needed for firmware configurations where controls arrive encrypted
rather than as standard HID.

**Independent Test**: `vendor_event(encode_vendor(...))` unit cases.

**Acceptance Scenarios**:

1. **Given** an encoded control payload for `cw` with `pulse=1`, **When** decoded, **Then**
   `{"kind":"control","control":"cw","pressed":True,"pulse":True}` is returned.
2. **Given** a `pressed` value outside `{0,1}` or a control index ≥6, **When** decoded,
   **Then** `None` is returned instead of an exception.
3. **Given** vendor input mode, **When** a pulse event arrives with `pressed=False`,
   **Then** no control event is dispatched.

### User Story 5 - Status reports: battery, lighting, online (Priority: P2)

Status replies update the UI without blocking input.

**Why this priority**: battery and lighting feedback is cosmetic but expected; parsing must
never kill the input loop.

**Independent Test**: unit cases for each status payload, including out-of-range values.

**Acceptance Scenarios**:

1. **Given** battery payload with percent `0xff`, **When** decoded, **Then**
   `percent` and `charging` are `None` and `millivolts` is still reported.
2. **Given** lighting readback `81 0b 88 11 00 00 <mode> <brightness>`, **When** decoded,
   **Then** kind `lighting` carries mode and brightness.
3. **Given** an unknown plain payload, **When** decoded, **Then** `None` is returned and the
   device loop continues.

### User Story 6 - Write commands at a bounded rate (Priority: P2)

Device writes are queued and paced so the firmware is not flooded, and status is refreshed
periodically.

**Why this priority**: flooding the vendor channel destabilizes the deck; unbounded queues
grow without limit.

**Independent Test**: code inspection plus `queue_commands` boundary assertions.

**Acceptance Scenarios**:

1. **Given** 24 queued commands, **When** another batch is queued, **Then**
   `Device is busy; retry shortly` is raised.
2. **Given** a write shorter than 64 bytes, **When** polling, **Then** `OSError` is raised
   rather than silently dropping the command.
3. **Given** 20 s elapsed since the last status request, **When** the loop polls, **Then**
   `STATUS_QUERIES` are enqueued.

### User Story 7 - Disconnect without leaking state (Priority: P3)

Unplugging releases grabs, clears queues and resets gesture state.

**Why this priority**: a stale grab blocks the keyboard for the rest of the session.

**Independent Test**: `connect()` failure paths plus `close()` behavior.

**Acceptance Scenarios**:

1. **Given** an active connection, **When** the device disconnects, **Then** the read raises
   `Device disconnected` and `close()` releases every grab and clears state.
2. **Given** held gestures, **When** the decoder resets, **Then** a release edge is produced
   for each held signature.

### Edge Cases

- Reports shorter than the minimum length for their id are ignored, not treated as errors.
- The last TEA block of a vendor report is truncated and MUST NOT be decrypted; decoding
  stops at byte 57.
- A payload longer than 64 bytes is rejected by `encode_vendor`.
- Unknown hidraw interfaces (anything other than `02`/`03`) are not opened.
- Multiple AU05 units require an explicit `serial` or `usb_path` selection.
- Non-blocking writes that raise `BlockingIOError` are retried on the next poll tick.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST discover AU05 by USB identity `idVendor=fff1`,
  `idProduct=00dd` using sysfs, and MUST report serial, product and USB path.
- **FR-002**: The system MUST require HID interfaces `02` and `03`; `02` is read-only,
  `03` is read-write; both MUST stay open for the lifetime of the connection (keepalive).
- **FR-003**: The system MUST open and grab every sibling `/dev/input/event*` with
  `EVIOCGRAB`, drain their reports, and refuse to start when no siblings exist.
- **FR-004**: Connect failures MUST roll back all opened descriptors and released grabs.
- **FR-005**: The system MUST refuse ambiguous device sets unless `serial` or `usb_path`
  narrows the choice.
- **FR-006**: Standard keyboard reports MUST produce at most one press edge per physical
  press, ignoring modifier-only setup/teardown reports.
- **FR-007**: Consumer reports MUST map to `consumer:<usage>` and mouse reports to
  `mouse:<buttons>`; wheel deltas MUST emit one pulse per detent.
- **FR-008**: Held state MUST be tracked per report id, and `reset()` MUST return release
  edges for everything held.
- **FR-009**: Gestures MUST implement single (immediate), double (250 ms window) and hold
  (500 ms) semantics with press-time binding snapshots.
- **FR-010**: Edge actions (momentary layer, push-to-talk voice, hold shortcuts) MUST start on
  press and end on release; pulse controls MUST never be held.
- **FR-011**: Vendor reports MUST be authenticated by structure (`0x55` prefix, 64 bytes) and
  decrypted with TEA; the truncated final block MUST NOT be decoded.
- **FR-012**: Vendor control events MUST validate control index and pressed value; invalid
  payloads MUST return `None`.
- **FR-013**: Battery, lighting and online status MUST be decoded without raising; unknown or
  out-of-range fields MUST degrade to `None`.
- **FR-014**: Command writes MUST be paced (one per 0.12 s), queued with a cap of 24, and
  rejected when oversized or short.
- **FR-015**: Status queries MUST be refreshed every 20 s while connected.
- **FR-016**: `EventBus` MUST be bounded per subscriber (128 events) and MUST drop the oldest
  event instead of blocking or growing.

### Key Entities

- **Device**: `id` (USB path), `serial`, `product`, `hidraw[]` (path + interface number),
  `events[]`; at most one selected per daemon.
- **Report signature**: string identifying a physical control source — `keyboard:<mods>:<keys>`,
  `consumer:<usage>`, `mouse:<buttons>`, `wheel:+|wheel:-`.
- **Vendor event**: `kind` ∈ {`control`, `battery`, `lighting`, `online`} with kind-specific
  fields.
- **Gesture state**: per control — press timestamp, deep-copied bindings, fired flag, edge
  flag; plus pending click deadlines.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Replaying the recorded session fixture yields exactly the expected press counts
  (4 buttons, 4 cw, 5 ccw) with no control left held.
- **SC-002**: A physical press produces exactly one action even when the firmware interleaves
  modifier-only reports (measured by decoder edge counts).
- **SC-003**: Double-click window is honored within ±1 tick of the fake clock at 250 ms;
  hold at 500 ms.
- **SC-004**: `vendor_event` returns `None`, never raises, for every malformed payload class
  covered by tests (bad length, bad prefix, wrong pressed value, control index ≥6).
- **SC-005**: Battery payloads with percent > 100 or charging not in `{0,1}` yield `None`
  fields while still reporting millivolts.
- **SC-006**: Connect failure leaves zero open descriptors and zero active grabs (verified by
  mock call counts).
- **SC-007**: Queuing beyond 24 pending commands raises instead of growing the queue.
- **SC-008**: `EventBus` memory per subscriber stays bounded at 128 events under a slow
  consumer.
- **SC-009**: The full test suite (`python3 -m unittest discover -s tests`) passes on Ubuntu
  20.04, 22.04 and 24.04 in CI.

## Verification Record

### 2026-12-03 — knob click and one-detent-one-step (0.6.10)

**Symptom**: rotation left/right switched sessions, but pressing the knob also opened a new
session, and one detent often jumped several sessions at once.

**Root cause**:

1. The knob click arrives as `keyboard:00:2a` (Backspace), not as a wheel pulse. The default
   mapping still routed `00:2a` to `ccw`, so a click executed the counter-clockwise binding
   instead of the `knob` binding.
2. One encoder detent is reported as a burst of 1–3 `wheel:+`/`wheel:-` pulses. `Gestures` fired
   every pulse immediately, so a single detent produced up to three actions.

**Fix**:

- `vibetool/config.py` — default mapping is `00:2a → knob`; the migration rewrites the old default
  only when that entry was never customised.
- `vibetool/gestures.py` — pulse controls accumulate in `self.pulses`; `tick()` fires one pending
  `single` action after the line stays quiet for `gestures.pulse_ms` (default 80 ms, clamped
  50–1000); `reset()` discards pending pulses. Non-pulse edges are unchanged.
- `vibetool/runtime.py` — `Gestures` is constructed with an 80 ms fallback so a config without
  `pulse_ms` still coalesces.
- `web/` — the window is editable as a slider in Settings (FR-018 in `config-profiles`).

**Evidence** (live capture from the deck with
`curl -sN http://127.0.0.1:8765/api/events`): one detent produced two or three `raw wheel:-`
events followed by exactly one `GESTURE ccw single`; the recorded run has 19 raw pulses and 13
gestures. The user confirmed left/right rotation works. Covered by `tests/test_core.py`
(coalescing and mapping migration), `tests/test_follow.py` and `tests/test_exec.py` (desktop
bindings and compact helper).

## Assumptions

- The TEA key and vendor framing are inherited from upstream reverse-engineering work cited in
  `THIRD_PARTY.md`; this project does not write firmware or key tables.
- Interface numbering (`02`, `03`) and the truncation rule for the final ciphertext block are
  hardware facts observed on the AU05 and not verifiable from code alone.
- Keepalive is achieved by holding both hidraw descriptors open; the claim "no disconnect
  after four idle seconds" cannot be proven in unit tests and is not a success criterion.
- Standard HID is the default input mode; vendor mode is opt-in and less exercised.
- On the tested unit the knob click arrives as `keyboard:00:2a` (Backspace) and rotation as
  `wheel:+`/`wheel:-`; the default mapping follows the recorded capture, not the earlier guess that
  read the click as a counter-clockwise tick.
- Gesture windows are constructor parameters with 250/500 ms defaults; changing them is a
  behavior change, not configuration.
