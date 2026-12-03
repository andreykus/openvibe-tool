# Tasks: Configuration, Profiles & Presets

**Feature**: `specs/config-profiles/` | **Status**: migrated — `[x]` means "present in code".

## Path Conventions

- Source: `vibetool/config.py`, `vibetool/presets.py`, `web/model.mjs`
- Tests: `tests/test_core.py`, `tests/test_presets_hardware.py`, `tests/model.test.mjs`,
  `tests/test_workspace.py`, `tests/test_follow.py`, `tests/test_runtime_api.py`

## Phase 1: Schema and defaults

- [x] T001 Define `VERSION`, `CONTROLS`, `TRIGGERS`, `ACTION_TYPES` in `vibetool/config.py`
- [x] T002 Implement `default_config()` with four layers, layer-0 voice/volume defaults
- [x] T003 Implement default AU05 signature mapping (six keyboard codes plus wheel)
- [x] T004 Implement `_string()` guard (type, length, NUL)
- [x] T005 Resolve the config path from `XDG_CONFIG_HOME` with `~/.config` fallback

## Phase 2: Validation

- [x] T006 Implement `validate_action()` for all 14 action types
- [x] T007 Reject invalid website URLs (scheme, whitespace, control chars, backslash)
- [x] T008 Validate application `argv` (non-empty, ≤128, string args) and optional `wm_class`
- [x] T009 Validate shortcut keys/mode/repeat; forbid repeating and macro-embedded hold shortcuts
- [x] T010 Enforce flat macros (≤100 steps, 0–30000 ms delays, no edge action types)
- [x] T011 Implement `validate()` for profiles (1–32), layers (exactly 4), controls and triggers
- [x] T012 Enforce rotation `single`-only and hold/PTT/momentary exclusivity
- [x] T013 Resolve profile references from actions, library macros and follow rules
- [x] T014 Validate the action library (≤16 per category, unique ids, matching category)
- [x] T015 Validate `auto_follow` (exact keys, ≤64 rules, at least one matcher per rule)
- [x] T016 Validate gesture windows and device settings (`grab` must be true, input mode, mapping ≤128)
- [x] T017 Validate voice settings: backend enum, timeouts, HTTPS or loopback URL, env-var credentials, no unknown keys
- [x] T018 Reject `voice.api_key` outright

## Phase 3: Persistence, migration, presets

- [x] T019 Implement `migrate()`: version 0 → 1, merge defaults, add `auto_follow`, validate
- [x] T020 Implement `ConfigStore` load path with error preservation (never rewrite a bad file)
- [x] T021 Implement atomic `save()`: temp file, fsync, `.bak` 0600, `os.replace`, directory fsync, temp cleanup
- [x] T022 Create the config directory with mode 0700
- [x] T023 Implement the five presets with deep copies (`workbuddy-*`, `codex-cli`, `claude-code`)
- [x] T024 Mirror defaults and constraints in `web/model.mjs` (actions, bindings, profiles, macros, rotation)

## Phase 4: Tests

- [x] T025 [P] Default config validates
- [x] T026 [P] Atomic save creates a backup
- [x] T027 [P] Invalid existing file is preserved and reported
- [x] T028 [P] Reject unsafe edge bindings and nested macros
- [x] T029 [P] Reject credentials and bad API URLs
- [x] T030 [P] Reject macro/profile references to missing profiles
- [x] T031 [P] Version migration upgrades and validates
- [x] T032 [P] Presets validate without replacing the active profile
- [x] T033 [P] Web model: action defaults serialize, bindings/inheritance resolve, macros round-trip
- [x] T034 [P] Library items: creation, usage counting and validation
- [x] T035 [P] Follow-section migration preserves the default profile
- [x] T036 [P] Save/export/import through the HTTP API

## Gaps (not covered — tracked for follow-up)

- [ ] T037 [US7] Add a parity test between `validate()` (Python) and `model.mjs` for every action type (the main risk under Principle III)
- [ ] T038 [US5/US6] Boundary tests: 32 profiles, 64 follow rules, 16+16 library items, 100 macro steps
- [ ] T039 [US2] Failure-path test for `.bak` creation and directory fsync errors
- [ ] T040 [US1] Version 0 migration with partially populated `voice`/`device`/`gestures`
- [ ] T041 [US6] Assert preset catalog contents (names, descriptions, per-key shortcut values)

## Dependencies & Execution Order

T037 is the highest-value gap: it is the only automated defense for the duplicated schema and
should be written before the next schema change. T038–T041 are independent additions to existing
test files.

## Notes

- Nothing in this list was written by the migration.
- T037 corresponds to the constitution's Principle III and is the reason that principle is
  currently enforced only by discipline.
