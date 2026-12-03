# Feature Specification: Actions & Virtual Input

**Feature Branch**: `main` (pre-existing feature, migrated)

**Created**: 2026-12-02

**Status**: migrated

**Input**: Reverse-engineered from `vibetool/actions.py`, `vibetool/uinput.py` and their tests. No
original specification existed; behavior below is derived from code and test assertions.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Bind a key to a shortcut (Priority: P1)

A user binds a control to `CTRL+SHIFT+A`. Pressing it makes the compositor see exactly that
chord, with modifiers not stuck afterwards.

**Why this priority**: shortcuts are the dominant mechanism for using the deck.

**Independent Test**: `parse_shortcut` unit cases plus `UInput`/`FakeInput` hold-ownership tests.

**Acceptance Scenarios**:

1. **Given** `"ctrl+shift+a"`, **When** parsed, **Then** key codes are returned in order and
   aliases (`CONTROL`, `RETURN`, `WIN`, `ESCAPE`) resolve.
2. **Given** an unknown name, a repeated key, or more than 12 keys, **When** parsed, **Then**
   `ValueError` is raised.
3. **Given** a shortcut press, **When** it finishes, **Then** every key it acquired is released
   in reverse order and keys held by another owner stay down.
4. **Given** two held shortcuts sharing `CTRL`, **When** one releases, **Then** `CTRL` stays
   down until the last owner releases.

### User Story 2 - Execute actions without blocking input (Priority: P1)

Actions run off the input thread, one at a time, cancellable, and a full queue reports an error
instead of stalling the deck.

**Why this priority**: a blocking action would freeze every button on the device.

**Independent Test**: `ActionRunner` submission and cancellation tests.

**Acceptance Scenarios**:

1. **Given** a submitted action, **When** the worker picks it up, **Then** it executes without
   blocking the caller.
2. **Given** 64 queued actions, **When** another is submitted, **Then** an `error` event with
   `Action queue full` is published.
3. **Given** a running action, **When** `cancel()` is called, **Then** the cancellation event is
   set, the queue is drained, and all held keys are released.
4. **Given** an action that raises, **When** it fails, **Then** the bus receives
   `Action failed (<ExceptionType>)` and no action content, text, URL or credentials appear in
   the message.

### User Story 3 - Macros (Priority: P1)

A macro runs its steps in order with delays and stops when cancelled.

**Why this priority**: presets and multi-step workflows depend on it.

**Independent Test**: `test_runtime_api.py` simulated macro with a delay and a shell step.

**Acceptance Scenarios**:

1. **Given** steps with `delay_ms`, **When** executed, **Then** the delay is cancellable and the
   next step only starts if not cancelled.
2. **Given** a macro containing a `shell` step in simulate mode, **When** executed, **Then** the
   step is reported as simulated and never executed.
3. **Given** nested macro steps, **When** cancellation arrives mid-way, **Then** remaining steps
   are skipped.

### User Story 4 - Volume and scroll (Priority: P2)

Volume actions map to media keys; scroll emits relative wheel movement.

**Why this priority**: common bindings, but replaceable by shortcuts.

**Independent Test**: code mapping and `FakeInput` publication.

**Acceptance Scenarios**:

1. **Given** `volume` with `up`/`down`/`mute`, **When** executed, **Then** `VOLUMEUP`,
   `VOLUMEDOWN`, `MUTE` are emitted respectively.
2. **Given** `scroll` with `up`/`down`, **When** executed, **Then** one relative wheel event
   (axis 8) with `+1`/`-1` is written.

### User Story 5 - Launch things (Priority: P2)

Application, website and shell actions run through a controlled process wrapper.

**Why this priority**: useful, and the riskiest part (it spawns processes).

**Independent Test**: `test_website.py` (URL validation and dispatch), `applications` focus
tests.

**Acceptance Scenarios**:

1. **Given** a website action, **When** executed, **Then** `xdg-open <url>` is spawned and the
   URL is not passed through a shell.
2. **Given** a shell action, **When** executed (not simulated), **Then** `/bin/sh -c <value>` is
   spawned in its own session with stdin/stdout/stderr detached.
3. **Given** an application action with a `wm_class`, **When** a matching window exists,
   **Then** it is focused and no process is spawned; otherwise the configured `argv` runs.

### User Story 6 - Simulate mode (Priority: P2)

`ulanzi-linux --simulate` (or `vibetool --simulate`) exercises the pipeline without touching
`/dev/uinput` or spawning anything.

**Why this priority**: it is the only way to inspect behavior on a machine without hardware.

**Independent Test**: `test_runtime_api.py::test_simulation_never_executes_shell_or_text_helper`.

**Acceptance Scenarios**:

1. **Given** simulate mode, **When** a `shortcut`/`scroll`/`text`/`shell` action is executed,
   **Then** a `simulated_action` event is published and no system call happens.
2. **Given** simulate mode, **When** a macro runs, **Then** `layer`/`profile`/`voice` still route
   to their collaborators while process actions stay simulated.

### User Story 7 - Clean teardown (Priority: P3)

Stopping the daemon releases every key and closes `/dev/uinput`.

**Why this priority**: a stuck modifier after exit breaks the whole session.

**Independent Test**: `close()`/`release_all()` behavior.

**Acceptance Scenarios**:

1. **Given** held keys, **When** `release_all()` runs, **Then** release events for all held codes
   are written and hold groups are cleared.
2. **Given** an open virtual device, **When** `close()` runs, **Then** `UI_DEV_DESTROY` is issued
   and the descriptor is closed.
3. **Given** the daemon stops, **When** `ActionRunner.close()` runs, **Then** the worker is
   cancelled, joined with a 3 s timeout, and the backend is closed.

### Edge Cases

- `parse_shortcut` receives a non-string, empty or whitespace-only value → `ValueError`.
- A shortcut repeats (`repeat > 1`) and cancellation arrives between repetitions → remaining
  repetitions are skipped.
- `hold_shortcut` raises while pressing → `release_all()` runs before the exception propagates.
- A process ignores `SIGTERM` → after 1 s it is killed with `SIGKILL`.
- A process runs longer than 300 s → the action fails with a timeout.
- Action type is unknown → nothing happens (no exception escapes the worker).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: `parse_shortcut` MUST accept `NAME+NAME` strings with the documented aliases,
  MUST reject unknown names, duplicates, empty input and more than 12 keys, and MUST return
  Linux key codes in input order.
- **FR-002**: The virtual device MUST be created through `/dev/uinput` with EV_KEY, EV_REL, the
  full key set and wheel axes registered, using the legacy `uinput_user_dev` header for old
  kernels.
- **FR-003**: Key emission MUST write `struct input_event` records followed by a `SYN_REPORT`.
- **FR-004**: `shortcut()` MUST press keys in order, hold for 25 ms (cancellable) and release in
  reverse order, releasing only keys it acquired.
- **FR-005**: `hold_shortcut()` MUST track ownership per owner and MUST NOT release a code still
  held by another owner.
- **FR-006**: `release_all()` MUST emit releases for every held code and clear all hold groups.
- **FR-007**: `scroll()` MUST emit one relative event on the wheel axis with the requested
  direction.
- **FR-008**: Actions MUST run on a single worker thread with a bounded queue of 64; a full queue
  MUST publish an error and MUST NOT block the caller.
- **FR-009**: Cancellation MUST set a fresh cancellation event, drain the queue and release all
  held keys.
- **FR-010**: Action kinds MUST be dispatched as implemented: `none`, `macro`, `layer`,
  `profile`, `voice`, `shortcut`, `scroll`, `volume`, `text`, `application`, `website`, `shell`.
- **FR-011**: Macros MUST execute steps sequentially with cancellable delays and MUST stop on
  cancellation.
- **FR-012**: Spawned processes MUST run detached in their own session with stdin/stdout/stderr
  discarded, a 300 s deadline, and `SIGTERM` → `SIGKILL` escalation.
- **FR-013**: Failures MUST be reported with the exception type only; action payloads, text,
  URLs and credentials MUST NOT be logged or published.
- **FR-014**: Simulate mode MUST publish `simulated_action` and MUST NOT open `/dev/uinput`,
  spawn processes, or call the text helper.
- **FR-015**: `volume` MUST map `up`/`down`/`mute` to the media key codes.
- **FR-016**: `close()` MUST destroy the virtual device, close the descriptor and join the worker
  within 3 s.

### Key Entities

- **Action**: dict with `type` plus kind-specific fields (`keys`, `operation`, `value`, `argv`,
  `url`, `wm_class`, `steps`, `repeat`, `direction`).
- **Hold group**: owner identifier → list of key codes currently pressed on its behalf.
- **Simulated event**: `simulated_action` with the action kind and, for shortcuts, the key string.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every valid shortcut string parses to the documented codes; every invalid form
  raises `ValueError` (covered by unit cases).
- **SC-002**: Two owners holding `CTRL` produce exactly one press and one release of `CTRL`
  across their lifetimes (no key repeats, no early release).
- **SC-003**: A cancelled shortcut releases all keys it acquired within one worker tick.
- **SC-004**: Submitting into a full queue produces one `error` event and returns immediately.
- **SC-005**: Failure messages contain the exception class name only — a test asserts that the
  action payload does not appear in the published event.
- **SC-006**: Simulate mode performs zero `open("/dev/uinput")`, zero `subprocess` spawns and
  zero text-helper calls.
- **SC-007**: A process exceeding 300 s is terminated with an error, and one ignoring `SIGTERM`
  is killed within ~1 s.
- **SC-008**: After `close()`, no held key remains and `/dev/uinput` is closed.

## Assumptions

- `/dev/uinput` is writable by the user through the `vibetool-input` group; the driver never runs
  as root (constitution, Technology & Platform Constraints).
- The compositor picks up the virtual device within ~100 ms after `UI_DEV_CREATE`; the code
  sleeps 0.1 s for that reason.
- `xdg-open` and `/bin/sh` exist on supported Ubuntu releases.
- Applications are focused by `wm_class` only where the windowing system exposes it; otherwise
  the configured `argv` is launched. On Wayland this falls back to launching.
- Text insertion is delegated to the text helper (separate feature) and is out of scope here.
- Process timeout, escalation and `/dev/uinput` wiring are exercised manually on hardware; unit
  tests mock them (see gaps in `tasks.md`).
