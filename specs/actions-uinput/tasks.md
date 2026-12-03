# Tasks: Actions & Virtual Input

**Feature**: `specs/actions-uinput/` | **Status**: migrated — tasks describe code already on
`main`. `[x]` means "present in code", not "verified in this session".

## Path Conventions

- Source: `vibetool/actions.py`, `vibetool/uinput.py`, `vibetool/applications.py` (lazy import)
- Tests: `tests/test_workspace.py`, `tests/test_website.py`, `tests/test_runtime_api.py`,
  `tests/test_core.py`, `tests/test_presets_hardware.py`

## Phase 1: Shortcut parsing and ABI tables

- [x] T001 Build the `KEYS` table (letters, digits, F1–F24, navigation, numpad, media, mouse buttons) in `vibetool/uinput.py`
- [x] T002 Implement `ALIASES` normalization (`CONTROL`, `RETURN`, `WIN`, `ESCAPE`)
- [x] T003 Implement `parse_shortcut` with validation: non-empty string, ≤12 keys, no duplicates, known names
- [x] T004 Register EV_KEY/EV_REL, all key codes and wheel axes on `open()`
- [x] T005 Write the legacy `uinput_user_dev` header and call `UI_DEV_CREATE`, then wait 0.1 s

## Phase 2: Emission and key ownership

- [x] T006 Implement `_event()` and `key()` with `SYN_REPORT` after each state change
- [x] T007 Implement `shortcut()`: press in order, 25 ms cancellable hold, reverse release
- [x] T008 Track acquired keys so `shortcut()` never releases codes owned by others
- [x] T009 Implement `hold_shortcut()` with `hold_groups` per owner and union-aware release
- [x] T010 Implement `scroll()` on wheel axis 8
- [x] T011 Implement `release_all()` and `close()` (`UI_DEV_DESTROY` + descriptor close)
- [x] T012 Implement `FakeInput` mirroring the backend interface for simulate mode

## Phase 3: Action runner

- [x] T013 Implement `ActionRunner` with daemon worker thread, queue of 64 and `RLock` guard
- [x] T014 Implement non-blocking `submit()` publishing `Action queue full` on overflow
- [x] T015 Implement `cancel()`: swap cancellation event, drain queue, release all keys
- [x] T016 Implement `_execute()` dispatch for all 12 action kinds
- [x] T017 Implement macro recursion with cancellable delays and per-step cancellation
- [x] T018 Implement `_process()` with detached session, discarded stdio, 300 s deadline
- [x] T019 Implement `terminate()` escalation (`SIGTERM` on the group, 1 s, `SIGKILL`)
- [x] T020 Publish failures as `Action failed (<type>)` without payloads
- [x] T021 Implement `close()` with 3 s join timeout and backend shutdown
- [x] T022 Route `application` through `focus_application()` with `argv` fallback
- [x] T023 Route `website` through `xdg-open` and `shell` through `/bin/sh -c`
- [x] T024 Keep `layer`/`profile`/`voice` routed to collaborators even in simulate mode

## Phase 4: Tests

- [x] T025 [P] `parse_shortcut` accept/reject cases (unknown, duplicate, too many, empty)
- [x] T026 [P] New shortcut and library-item validation
- [x] T027 [P] Inherited held shortcut releases and cancellation clears state
- [x] T028 [P] Explicit `none` blocks inheritance
- [x] T029 [P] `repeat` obeys cancellation between repetitions
- [x] T030 [P] Overlapping held modifiers and taps preserve ownership
- [x] T031 [P] Application discovery quoting, hidden entries and field codes
- [x] T032 [P] Application focus matches window class without executing a shell
- [x] T033 [P] Website URL validation and dispatch to `xdg-open`, including shell-metacharacter URL
- [x] T034 [P] Simulate mode never executes shell or the text helper

## Gaps (not covered — tracked for follow-up)

- [ ] T035 [US2/US5] Test `terminate()` escalation: a `SIGTERM`-ignoring child is killed after ~1 s
- [ ] T036 [US2/US5] Test the 300 s deadline raises `TimeoutError` without leaving a child behind
- [ ] T037 [US1] Test `UInput.open()`: assert ioctl sequence, header bytes and `UI_DEV_CREATE`
- [ ] T038 [US2] Test queue overflow publishes exactly one `Action queue full` error
- [ ] T039 [US7] Test `close()` joins within 3 s and releases keys when the worker is busy
- [ ] T040 [US4] Test `volume` mapping to `VOLUMEUP` / `VOLUMEDOWN` / `MUTE`
- [ ] T041 [US5] Test successful `shell`/`website` process completion, not only dispatch

## Dependencies & Execution Order

Gaps are independent. T035/T036 share the process-wrapper harness; T037 needs fd mocks similar to
`DeviceTests`; T038–T040 are small single-assertion additions to existing files.

## Notes

- Nothing here was written by the migration; the artifacts only describe existing code.
- T035–T041 explain why Principle V is PARTIAL for this feature. Closing T035–T037 is the highest
  value: they cover the failure modes that can leave a stuck modifier or an orphan process.
