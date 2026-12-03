# Tasks: AU05 Protocol & Device Pipeline

**Feature**: `specs/au05-protocol/` | **Status**: migrated — all tasks below describe work that
already exists on `main`. `[x]` means "present in code", not "verified in this session".

**Format**: `[ID] [P?] [Story] Description` — `[P]` marks tasks that touch independent files.

## Path Conventions

- Source: `vibetool/protocol.py`, `vibetool/device.py`, `vibetool/events.py`, `vibetool/gestures.py`
- Tests: `tests/test_core.py`, `tests/fixtures/au05-standard-session.json`

## Phase 1: Protocol decoding (US2, US4, US5)

- [x] T001 Implement TEA block encrypt/decrypt with 32 rounds and the upstream key in `vibetool/protocol.py`
- [x] T002 Implement `encode_vendor` (64-byte padding, `0x55` prefix, >64 bytes rejected)
- [x] T003 Implement `decode_vendor` (length/prefix validation, stop before truncated final block)
- [x] T004 Implement `vendor_event` classification for control / battery / lighting / online
- [x] T005 Validate control index (<6) and pressed value (`{0,1}`) without raising
- [x] T006 Implement `StandardDecoder` for keyboard (id 3), consumer (id 1) and mouse/wheel (id 2) reports
- [x] T007 Deduplicate modifier-only reports by comparing the non-modifier key set
- [x] T008 Emit wheel pulses per detent and never hold pulse controls
- [x] T009 Implement `decode_vendor`/`reset()` release edges for held signatures
- [x] T010 Define `STATUS_QUERIES` and `lighting_commands` with mode/brightness range checks

## Phase 2: Device acquisition and I/O (US1, US6, US7)

- [x] T011 Implement `discover()` over `/sys/class/hidraw` filtered by `fff1:00dd`, attaching hidraw interfaces and evdev siblings
- [x] T012 Implement `Device.connect()` with serial/USB-path filtering and ambiguity rejection
- [x] T013 Require interfaces `02` (RO) and `03` (RDWR); keep both descriptors open for keepalive
- [x] T014 Grab every evdev sibling with `EVIOCGRAB` and drain their reports
- [x] T015 Roll back all descriptors and grabs on any connect failure
- [x] T016 Implement `poll()` with `select` + non-blocking reads and disconnect detection
- [x] T017 Implement command queue (cap 24), write pacing (0.12 s) and 64-byte write validation
- [x] T018 Refresh status queries every 20 s while connected
- [x] T019 Implement `close()` that releases grabs, closes descriptors and clears state
- [x] T020 Dispatch standard reports through the decoder and vendor frames through `vendor_event`

## Phase 3: Gestures and fan-out (US3)

- [x] T021 Implement single-click immediate resolution for bindings without double/hold
- [x] T022 Implement double-click window (250 ms) with pending-click cancellation on hold
- [x] T023 Implement hold (500 ms) firing once with press-time binding snapshot
- [x] T024 Implement edge actions: `momentary_layer`, `voice` push-to-talk, `shortcut` in hold mode
- [x] T025 Implement `reset()` emitting release for every held edge control
- [x] T026 Implement `EventBus` with per-subscriber bounded queue (128) and drop-oldest policy

## Phase 4: Tests (US1–US7)

- [x] T027 [P] Protocol vectors: `test_known_vector`, `test_truncated_transport`, vendor identity case
- [x] T028 [P] Battery decoding incl. out-of-range percent and charging
- [x] T029 [P] Keyboard rollover, independent reports, chord modifier-first and key-first release
- [x] T030 [P] Chord reset and changed-key-set behavior
- [x] T031 [P] Recorded physical session fixture replay with expected press counts
- [x] T032 [P] Wheel pulses and empty wheel report
- [x] T033 [P] Gesture matrix: immediate, double, single-after-window, second-held-as-double, hold-consumes-click, press snapshot, PTT/reset, rotation never held
- [x] T034 [P] Device: grab-failure rollback, ambiguous devices refused, discovery excludes other keyboards

## Gaps (not covered — tracked for follow-up)

- [ ] T035 [US6] Test `Device.poll()` pacing: 0.12 s spacing, `BlockingIOError` retry, short-write `OSError`
- [ ] T036 [US6] Test status refresh scheduling (20 s) and queue-cap error at 24 commands
- [ ] T037 [US7] Test disconnect path: zero-length read raises `Device disconnected`, descriptors and grabs are released
- [ ] T038 [US4] Test vendor-mode dispatch filter in `poll()` (`pulse` + `pressed` combination)
- [ ] T039 [US2/US3] Test `EventBus` drop-oldest under a full queue and unsubscribe behavior
- [ ] T040 [US1] Test `discover()` on real symlink layouts (`/sys/class/hidraw` resolve chains) beyond the single mocked fixture

## Dependencies & Execution Order

Migrated code has no ordering constraints; follow-up gaps are independent and can be closed in
any order. T035–T037 share descriptor mocks and are cheapest to do together.

## Notes

- All tasks reference code that exists; nothing here was written by this migration.
- Gaps T035–T040 are the reason Principle V coverage is marked PARTIAL in `plan.md`.
