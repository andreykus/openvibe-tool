# Tasks: Per-Application Profiles (Follow)

**Feature**: `specs/app-follow/` | **Status**: migrated — `[x]` means "present in code".

## Path Conventions

- Source: `vibetool/follow.py`, `vibetool/applications.py`, `vibetool/cli_terminal.py`,
  `vibetool/runtime.py` (follow loop), `web/follow.mjs`
- Tests: `tests/test_follow.py`, `tests/test_workspace.py`, `tests/test_runtime_api.py`

## Phase 1: Window observation

- [x] T001 Implement `availability()` (X11 + `xprop`) with a localized reason
- [x] T002 Implement `_query()` with a 0.5 s timeout and `OSError` on failure
- [x] T003 Implement `window_info()` with id validation, quoted-string unescaping and length caps
- [x] T004 Implement `active_window()` handling `_NET_ACTIVE_WINDOW` and `0x0`
- [x] T005 Implement `windows()` enumeration capped at 128 with per-window failure tolerance

## Phase 2: Matching and selection

- [x] T006 Implement `match_rule()` (first match, class components, title substring, exact role)
- [x] T007 Implement `Runtime.update_follow()` with identity caching and `state_changed` on change
- [x] T008 Cancel held keys and pending gestures when the target changes
- [x] T009 Implement the 0.4 s follow loop that skips disabled/unavailable/errored states
- [x] T010 Reset follow selection on config save
- [x] T011 Add `default_settings()` used by config migration
- [x] T012 Implement the rules editor in `web/follow.mjs` (window picker, matchers, profile/layer)

## Phase 3: Launching

- [x] T013 Implement `.desktop` discovery with type/hidden filtering and XDG data dirs
- [x] T014 Implement field-code handling (`%c`, `%k`, `%i`, dropped `%f/%F/%u/%U`, reject others)
- [x] T015 Prefix `Terminal=true` entries with `x-terminal-emulator -e`
- [x] T016 Deduplicate by relative path, sort by name, cap at 256, prefer `gtk-launch`
- [x] T017 Implement `focus_application()` via `wmctrl -lx`/`-ia` on X11 only
- [x] T018 Implement `cli_terminal.launch()` with binary resolution and fixed `--role`/`--title`
- [x] T019 Expose `/api/windows` and `/api/applications` to the UI

## Phase 4: Tests

- [x] T020 [P] Migration preserves the default profile and disables following
- [x] T021 [P] Rule matches class/title/role and first rule wins
- [x] T022 [P] Validation rejects catch-all rules and missing profiles
- [x] T023 [P] xprop unicode properties and no-active-window handling
- [x] T024 [P] Follow switch, return to default, released held keys, no disk writes
- [x] T025 [P] CLI presets avoid WorkBuddy voice and exit shortcuts
- [x] T026 [P] CLI launcher uses a fixed role and exact argv
- [x] T027 [P] Application discovery quoting, hidden entries and field codes
- [x] T028 [P] Application focus matches window class without executing a shell
- [x] T029 [P] Window listing and CLI launcher are bounded over HTTP

## Gaps (not covered — tracked for follow-up)

- [ ] T030 [US4] Test `focus_application()` activation success path with a `wmctrl` stub
- [ ] T031 [US4] Test discovery with >256 entries and duplicate relative paths across XDG dirs
- [ ] T032 [US4] Test the `gtk-launch` branch and the `Terminal=true` fallback with fixtures
- [ ] T033 [US5] Test loop cadence: disabled settings produce zero `xprop` calls over N ticks
- [ ] T034 [US3] Test `xprop` timeout converted to `OSError` while preserving the last selection

## Dependencies & Execution Order

T031–T032 are fixture-only and belong next to the existing discovery tests. T030/T033 need stubs
for `subprocess.run` and a fake clock; they are cheap and close the loop's main risks.

## Notes

- Nothing here was written by the migration.
- Wayland support is not a gap but a deliberate scope decision (X11-only, reported honestly).
