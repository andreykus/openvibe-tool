# Tasks: OpenCode Preset

**Input**: `specs/002-opencode-preset/` — spec.md, plan.md, research.md, data-model.md, contracts/

**Prerequisites**: plan.md ✅, spec.md ✅, research.md ✅, data-model.md ✅, contracts/ ✅

**Tests**: included — the project constitution makes the test gates mandatory.

**Status**: implemented — `[X]` means the code exists and the gates pass; nothing here was written
by this task list.

## Path Conventions

- Presets: `vibetool/presets.py`
- Launchers: `vibetool/cli_terminal.py`, `packaging/vibetool-opencode*`
- API: `vibetool/server.py`, `vibetool/runtime.py`
- UI: `web/app.js`, `web/follow.mjs`, `web/scenes.mjs`, `web/index.html`
- Catalogs: `locales/{zh,en,ru}.json`
- Tests: `tests/test_follow.py`, `tests/test_presets_hardware.py`, `tests/test_runtime_api.py`,
  `tests/i18n.test.mjs`

## Phase 1: Setup

- [X] T001 Add `opencode` and `opencode-desktop` to the preset catalog per `data-model.md` (`Preset entry.id`) with name/description keys in `vibetool/presets.py`
- [X] T002 Add catalog keys `preset.opencode.*`, `preset.opencode_desktop.*`, `preset.label.command_palette`, `preset.label.compact` in `locales/zh.json`, `locales/en.json`, `locales/ru.json`
- [X] T003 Register the OpenCode tools per `data-model.md` (`Tool mapping.Tool id`) and desktop binary discovery in `vibetool/cli_terminal.py`

## Phase 2: Foundational

- [X] T004 Define the binding layout for both profiles per `data-model.md` (`Preset entry.profile.layers`, `Bindings.top`, `Bindings.middle`, `Bindings.bottom`, `Bindings.knob`, `Bindings.ccw`, `Bindings.cw`) in `vibetool/presets.py`
- [X] T005 Add `POST /api/profile` validating `id` and switching the session profile per `data-model.md` (`Runtime selection.active_profile`, `Runtime selection.active_layer`) in `vibetool/server.py` and `vibetool/runtime.py`
- [X] T006 Expose `active_profile` through `/api/state` after a switch in `vibetool/runtime.py`

## Phase 3: User Story 1 — Drive OpenCode from the deck (P1) 🎯

**Goal**: the six bindings work against a focused OpenCode window.
**Independent test**: `/api/presets` returns both ids and the six expected actions; preset validates.

- [X] T007 [P] [US1] Lock the shortcut bindings (`RIGHTALT` hold, `ENTER`, `ESC`, `CTRL+P`) per `data-model.md` (`Bindings.*.single`) in `vibetool/presets.py`
- [X] T008 [P] [US1] Implement rotation as leader macros (`CTRL+X` + 60 ms + `N`/`C`) per `data-model.md` (`Bindings.ccw`, `Bindings.cw`) in `vibetool/presets.py`
- [X] T009 [P] [US1] Ensure both presets pass the schema validator (four layers, single binding per control) in `tests/test_presets_hardware.py`
- [X] T010 [US1] Assert the two profiles appear in the catalog with six bindings in `tests/test_follow.py`

## Phase 4: User Story 2 — Separate profiles for CLI and desktop (P1)

**Goal**: each launcher starts its tool and activates the matching profile.
**Independent test**: launcher tests assert activation ids and argv.

- [X] T011 [P] [US2] Add `PROFILE_FOR_TOOL` and best-effort `activate_profile()` per `data-model.md` (`Tool mapping.Profile activated`) in `vibetool/cli_terminal.py`
- [X] T012 [P] [US2] Implement `launch_desktop()` with `PATH` → `/opt/OpenCode` resolution per `data-model.md` (`Tool mapping.Window identity`) in `vibetool/cli_terminal.py`
- [X] T013 [P] [US2] Add `packaging/vibetool-opencode` and `packaging/vibetool-opencode-desktop` wrappers plus desktop entries
- [X] T014 [US2] Install the wrappers and entries from `scripts/build-deb.sh`
- [X] T015 [US2] Test activation order and desktop argv in `tests/test_follow.py` (`ProfileActivationTests`, `DesktopLauncherTests`)
- [X] T016 [US2] Reject an unknown profile id with 400 without touching the file per `contracts/opencode-integration.md` (invariant 3) in `tests/test_runtime_api.py`

## Phase 5: User Story 3 — Automatic switching (P3)

**Goal**: CLI setup wires both profiles and both window rules.
**Independent test**: follow setup adds two profiles and two rules, idempotently.

- [X] T017 [US3] Include both profile ids in the profile/rule limit checks per `data-model.md` (`Follow rule`) in `web/app.js`
- [X] T018 [US3] Create the role rule and the WM-class rule (`ai.opencode.desktop`) per `data-model.md` (`Follow rule.id`, `Follow rule.profile`, `Follow rule.layer`, `Follow rule.role`, `Follow rule.wm_class`) in `web/app.js`
- [X] T019 [US3] Add the desktop launch button and its wiring in `web/index.html` and `web/follow.mjs`
- [X] T020 [US3] Add preset symbols for the new ids in `web/app.js` and `web/scenes.mjs`
- [X] T021 [US3] Cover the setup flow in the browser smoke script (profiles created, rule count, no duplicates); the follow step needs an X11-capable session in `tests/browser-smoke.mjs`

## Phase 6: Polish & Cross-cutting

- [X] T022 Localize every new user-visible string in three catalogs and add the parity assertion in `tests/i18n.test.mjs`
- [X] T023 Document both launch paths and the rotation commands in `README.md` and `docs/auto-follow.md`
- [X] T024 Keep the display name (VibeTool) separate from ids, binaries and config paths in `packaging/*.desktop` and `vibetool/__main__.py`
- [X] T025 Run the gates (`ruff check .`, `unittest`, `node --test`, `build-deb.sh`) and record the result in `specs/002-opencode-preset/quickstart.md`

## Dependencies & story order

```text
Phase 1 (T001–T003) → Phase 2 (T004–T006) → US1 (T007–T010) → US2 (T011–T016) → US3 (T017–T021) → Polish
```

- US1 depends only on the catalog and presets (T004).
- US2 depends on T005 (`/api/profile`) and the tool registry (T003).
- US3 depends on both profiles existing (US1) and the rule schema.
- Polish requires all stories.

## Parallel execution examples

- **US1**: T007, T008 and T009 touch different concerns (bindings, macros, validation tests) and can
  run together once T004 lands.
- **US2**: T011, T012 and T013 are separate files (`cli_terminal.py`, packaging wrappers, entries).
- **US3**: T019 and T020 are independent files (`web/index.html`, `web/follow.mjs` vs
  `web/app.js`, `web/scenes.mjs`).

## MVP scope

User Story 1 alone: catalog entries and working bindings. It is independently demonstrable with the
preset applied manually; the launcher split (US2) and automatic switching (US3) follow.

## Format validation

Every task uses `- [ ] TNNN [P?] [USn?] <action> <file path>`; setup, foundational and polish tasks
carry no story label; story phases carry `[USn]`; parallel markers only where file sets are disjoint.
