# Tasks: Desktop application shell

**Input**: Design documents from `/specs/008-desktop-shell/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`

**Tests**: Included because the plan and constitution require a typecheck/test gate for `desktop/`.

**Organization**: Tasks are grouped by user story. US1 is the MVP; US2 and US3 add background
behaviour.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no incomplete dependency)
- **[Story]**: `[US1]`, `[US2]`, `[US3]`; omitted for setup, foundational and polish tasks
- Every task names the exact file(s) it changes

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 Create the `desktop/` project skeleton with `desktop/package.json`, `desktop/tsconfig.json`, `desktop/src/`, `desktop/test/`
- [X] T002 [P] Add pinned build scripts (`esbuild` → `desktop/dist`, `typecheck`, `test`) in `desktop/package.json`
- [X] T003 [P] Add `desktop/vitest.config.ts` and a smoke test in `desktop/test/smoke.test.ts`
- [X] T004 [P] Add the application entry `packaging/vibetool-desktop.desktop` (icon, categories, `Exec=/usr/bin/vibetool-desktop`)
- [X] T005 Add Electron system library dependencies to `packaging/control` (`libnss3`, `libasound2`, `libgbm1`, GTK/Wayland libs as needed)
- [X] T006 [P] Add the launcher `packaging/vibetool-desktop` that execs the packaged Electron binary under `/opt/vibetool-desktop`
- [X] T007 [P] Add the desktop icon reference and verify the package uses the existing `vibetool` icon

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: shared settings, driver client, navigation policy and app skeleton. No user story
starts before this phase.

- [X] T008 Implement `desktop/src/settings.ts`: load/save `desktop.json` with atomic write and validation per `data-model.md` `DesktopSettings.version`, `DesktopSettings.window.x`, `DesktopSettings.window.y`, `DesktopSettings.window.width`, `DesktopSettings.window.height`, `DesktopSettings.window.maximized`, `DesktopSettings.autostart`
- [X] T009 [P] Add `desktop/test/settings.test.ts` covering the same `DesktopSettings.*` constraints: version mismatch, strict booleans, size bounds, unknown keys, monitor clamping
- [X] T010 Implement `desktop/src/driver.ts`: fixed base URL, ensure-running via `systemctl --user start vibetool.service` with `Popen` fallback, status polling and never-stop behaviour per `data-model.md` `DriverConnection.base_url`, `DriverConnection.state`, `DriverConnection.profile`, `DriverConnection.device_connected`, `DriverConnection.last_error` and `contracts/driver-http.md`
- [X] T011 [P] Add `desktop/test/driver.test.ts` for the start command, fallback, status transitions and "quit never stops the driver"
- [X] T012 Implement `desktop/src/navigation.ts`: allow only the `http://127.0.0.1:8765` origin, block other navigations and routes external links to the system browser
- [X] T013 [P] Add `desktop/test/navigation.test.ts` for allowed/blocked origins and external-link handling
- [X] T014 Implement the `desktop/src/main.ts` skeleton: application id `ru.bushoff.VibeTool`, single-instance lock, second-instance activation hook, and `--hidden/--open/--version/--help` parsing per `contracts/shell-cli.md` (`ShellInstance.application_id`)
- [X] T015 [P] Add `desktop/test/cli.test.ts` for flag parsing, unknown-flag exit 2 and activation forwarding
- [ ] T016 [P] Add `desktop/test/helpers.ts` with fake BrowserWindow/Tray/shell factories used by later tests

**Checkpoint**: settings, driver client, navigation policy, CLI and test harness are ready.

---

## Phase 3: User Story 1 - Open VibeTool as a normal desktop app (Priority: P1) 🎯 MVP

**Goal**: one window with the existing UI, single instance, remembered geometry, shared state.

**Independent Test**: launch the app, verify the UI and a saved binding, relaunch and confirm the
same window is focused, then close and check the driver still runs.

- [X] T017 [US1] Implement `desktop/src/window.ts`: `BrowserWindow` with `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, loading only `http://127.0.0.1:8765`, and the offline/starting status surface
- [X] T018 [US1] Wire `desktop/src/main.ts` to create the window, restore geometry from `DesktopSettings.window.*`, track `ShellInstance.window_visible`, and focus it on `second-instance`
- [X] T019 [US1] Persist geometry and maximized state on move/resize/close through `desktop/src/settings.ts` (`DesktopSettings.window.x`, `.y`, `.width`, `.height`, `.maximized`)
- [ ] T020 [P] [US1] Add `desktop/test/window.test.ts` for geometry restore/clamp, blocked navigation and the offline retry surface
- [X] T021 [US1] Add an actionable driver-offline state (retry + "start driver") instead of a blank window, using `DriverConnection.state` and `DriverConnection.last_error`
- [ ] T022 [US1] Verify shared state end-to-end: a binding saved in the window appears in the browser page and vice versa (`quickstart.md` §1)

**Checkpoint**: US1 works independently; the deck is not required for this story.

---

## Phase 4: User Story 2 - Keep the deck working when the window is closed (Priority: P2)

**Goal**: tray entry, close-to-tray, quit vs stop-driver, no-tray fallback, status.

**Independent Test**: close the window, use deck controls, reopen from the tray; quit and confirm
the driver keeps running; run with the tray disabled and confirm the shell exits on close.

- [X] T023 [US2] Implement `desktop/src/tray.ts` with the menu from `contracts/tray-menu.md` and status from `data-model.md` `TrayState.driver`, `TrayState.device`, `TrayState.profile`, `TrayState.voice`
- [X] T024 [US2] Implement close policy: hide to tray when a tray exists; exit the shell when it does not (`ShellInstance.tray_available`, `VIBETOOL_DESKTOP_DISABLE_TRAY`)
- [X] T025 [US2] Implement the explicit "Остановить драйвер" action with confirmation and the "Выход" action that never stops the driver (`ShellInstance.exit_reason`)
- [X] T026 [P] [US2] Add tray labels to `locales/ru.json`, `locales/en.json`, `locales/zh.json` under `ui.desktop.*`; keep parity with `tests/test_i18n.py`
- [X] T027 [P] [US2] Add `desktop/test/tray.test.ts` for menu command mapping, status refresh and quit-vs-stop semantics
- [X] T028 [US2] Wire the tray into `desktop/src/main.ts`, refresh status at most once per second, and stop polling when the tray is unavailable
- [ ] T029 [US2] Verify other services are untouched: `pgrep -af opencode` before/after quit, and the shell never calls their endpoints

**Checkpoint**: US1 and US2 work independently; closing the window never interrupts the deck.

---

## Phase 5: User Story 3 - Start at login and stay out of the way (Priority: P3)

**Goal**: opt-in autostart with hidden tray, no-tray fallback, driver ready after login.

**Independent Test**: enable autostart, verify the XDG entry, log out/in, confirm the driver runs
and no window steals focus; disable and confirm nothing starts.

- [X] T030 [US3] Implement `desktop/src/autostart.ts`: create/remove `~/.config/autostart/bushoff-ulanzi.desktop` exactly as `contracts/autostart-entry.md`, reconcile with `DesktopSettings.autostart` (`AutostartEntry.Type`, `AutostartEntry.Name`, `AutostartEntry.Exec`, `AutostartEntry.Icon`, `AutostartEntry.X-GNOME-Autostart-enabled`, `AutostartEntry.NoDisplay`)
- [X] T031 [US3] Implement `--hidden` behaviour: with a tray stay hidden; without a tray ensure the driver and exit 0 (`ShellInstance.hidden_at_start`)
- [X] T032 [P] [US3] Add `desktop/test/autostart.test.ts` for file content, toggle, reconcile and foreign-file handling
- [X] T033 [US3] Add the "Запускать при входе" tray item and checkmark, calling `desktop/src/autostart.ts`
- [ ] T034 [US3] Verify login behaviour with `quickstart.md` §4, including the no-tray variant

**Checkpoint**: all three stories are independently functional.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T035 [P] Document the shell in `README.md`: launch, tray, autostart, no-tray, package size, security model
- [X] T036 Package the built `desktop/dist` under `/opt/vibetool-desktop` in `scripts/build-deb.sh`; verify with `dpkg -c dist/vibetool_<version>_all.deb`
- [X] T037 [P] Security review of `desktop/src/main.ts` and `desktop/src/window.ts`: context isolation, no remote origin, token kept in memory, no auto-update
- [ ] T038 Run every scenario in `specs/008-desktop-shell/quickstart.md` and record results
- [X] T039 Run the full gate: `npm run typecheck`, `npm test` in `desktop/`, `pytest`, `node --test tests/*.mjs`, `ruff check .`, `./scripts/build-deb.sh`
- [ ] T040 Update `specs/008-desktop-shell/quickstart.md` and the plan if validation found a behaviour difference; commit the documentation

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies.
- **Foundational (Phase 2)**: depends on Setup; blocks every user story.
- **US1 (Phase 3)**: depends on Foundational.
- **US2 (Phase 4)**: depends on Foundational; integrates with US1 but its tray/quit logic is independently testable.
- **US3 (Phase 5)**: depends on Foundational and on the tray from US2 for the hidden-tray path.
- **Polish (Phase 6)**: depends on the stories being complete.

### User Story Dependencies

- **US1**: no story dependency.
- **US2**: needs `DriverConnection` (T010) but not the window implementation; can run in parallel with US1 after Foundational.
- **US3**: needs the tray from US2 for the "hidden in tray" path; the no-tray path can be tested earlier with the env hook.

### Parallel Opportunities

- Setup: T002, T003, T004, T006, T007 in parallel after T001.
- Foundational: T009, T011, T013, T015, T016 in parallel with their implementations.
- US1: T020 in parallel with T017–T019.
- US2: T026, T027 in parallel with T023–T025.
- US3: T032 in parallel with T030–T031.
- Polish: T035, T037 in parallel.

### Suggested MVP

US1 only: T001–T022. It delivers a real window with the existing UI, single instance, remembered
geometry and shared state. Stop and validate before adding the tray and autostart.

## Implementation Strategy

1. Setup + Foundational (T001–T016) — buildable shell with no window yet.
2. US1 (T017–T022) — MVP window; validate quickstart §1.
3. US2 (T023–T029) — tray and lifecycle; validate §2, §3, §5.
4. US3 (T030–T034) — autostart; validate §4.
5. Polish (T035–T040) — packaging, security, full gate.

## Notes

- `vibetool/` stays untouched and stdlib-only; all tasks here live under `desktop/`, `packaging/`, `locales/` and `specs/`.
- Every user-visible string goes through the existing catalogs; no hardcoded tray labels.
- The shell never stops the driver except through the explicit tray action (Q1).
- The shell never starts/stops OpenCode, PTY or voice-backend services.
