# Tasks: Daemon Runtime & CLI

**Feature**: `specs/daemon-runtime/` | **Status**: migrated — `[x]` means "present in code".

## Path Conventions

- Source: `vibetool/runtime.py`, `vibetool/__main__.py`
- Tests: `tests/test_runtime_api.py`, `tests/test_workspace.py`

## Phase 1: Composition

- [x] T001 Build `Runtime` from store, bus, backend, helper, voice, runner, gestures and device
- [x] T002 Choose `FakeInput` in simulation and `UInput` otherwise
- [x] T003 Implement `selection()` preferring the follow selection
- [x] T004 Start device and follow threads from `start()`

## Phase 2: Device loop

- [x] T005 Implement the 10 ms loop with lock-scoped state changes
- [x] T006 Implement the 3 s rescan and conditional connect (skip on config error)
- [x] T007 Implement refresh requests (cancel, close, immediate rescan)
- [x] T008 Handle `OSError` from polling: cancel, close, record status, publish on change
- [x] T009 Expire pending lighting operations after 5 s
- [x] T010 Tick gestures, expire previews, run `voice.tick()` outside the lock

## Phase 3: Dispatch

- [x] T011 Implement `bindings()` with overlays, inheritance and edge-action collapse
- [x] T012 Implement `raw_event()` (publish raw, map signature, rotation pulses)
- [x] T013 Implement `control_event()` validation and suppression rules
- [x] T014 Implement `dispatch()` routing for all action kinds
- [x] T015 Implement `switch()` (gesture reset, overlay clear, follow vs stored selection)
- [x] T016 Implement `deliver_text()` for X11, Wayland and simulation
- [x] T017 Implement `device_status()` incl. lighting confirmation and offline clearing

## Phase 4: Control surfaces

- [x] T018 Implement `set_lighting()` refusals and pending operation bookkeeping
- [x] T019 Implement `read_device_status()`, `preview()`, `cancel()`
- [x] T020 Implement `save()` (validate → persist → reset follow → cancel → rebuild → refresh)
- [x] T021 Implement `state()` and `capabilities()`
- [x] T022 Implement `close()` with bounded joins and ordered teardown

## Phase 5: CLI

- [x] T023 Implement `--version`, `--simulate`, `--config`, `--port`
- [x] T024 Implement `--diagnose` (read-only JSON, no runtime construction)
- [x] T025 Handle server bind failure (close runtime, exit 1)
- [x] T026 Install SIGINT/SIGTERM handlers with single shutdown and `finally` cleanup

## Phase 6: Tests

- [x] T027 [P] Preview suppresses execution
- [x] T028 [P] Momentary layer releases the original binding
- [x] T029 [P] Cancel clears keys, pending gestures and voice
- [x] T030 [P] Failed save preserves the running configuration
- [x] T031 [P] Simulation never executes shell or the text helper
- [x] T032 [P] Macro cancellation
- [x] T033 [P] Slow subscriber stays bounded

## Gaps (not covered — tracked for follow-up)

- [ ] T034 [US1] Test the loop's connect → disconnect → reconnect cycle with a stubbed `Device`
- [ ] T035 [US3] Test the lighting confirmation timeout transitioning to `timeout`
- [ ] T036 [US4] Test preview expiry publishes `state_changed` exactly once
- [ ] T037 [US6] Test `--diagnose` output shape and that no runtime is constructed
- [ ] T038 [US7] Test `close()` join timeouts still release keys
- [ ] T039 [US1] Test that a config error suppresses connect attempts
- [ ] T040 [US6] Test CLI exit code and message when the port is already bound

## Dependencies & Execution Order

T034/T036 need a fake clock and stubbed device; T035 follows from T034's harness. T037–T040 are
small and independent, suitable for a single follow-up change.

## Notes

- Nothing here was written by the migration.
- The loop is the least tested component; stubbing `Device`, `discover` and `time.monotonic` is the
  prerequisite for closing T034–T036.
