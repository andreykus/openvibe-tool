# Feature Specification: OpenCode Preset

**Feature Branch**: `main`

**Created**: 2026-12-02

**Status**: implemented

**Input**: User description: "сделай профиль для opencode, как для Codex/Claude"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Drive OpenCode from the deck (Priority: P1)

A user who works in the OpenCode terminal gets a ready profile: hold the top key to dictate, the
middle key sends, the bottom key interrupts, and the knob opens the command palette.

**Why this priority**: without a preset every OpenCode user configures six bindings by hand.

**Independent Test**: open the preset catalog, apply the OpenCode preset, verify the six bindings
and the profile structure validate.

**Acceptance Scenarios**:

1. **Given** the preset catalog, **When** it is fetched, **Then** it contains `opencode` with a
   name, a description and four layers.
2. **Given** the OpenCode preset applied, **When** the top key is held, **Then** the built-in voice
   records until release (no fcitx5-vinput dependency).
3. **Given** the preset, **When** the middle key is pressed, **Then** `ENTER` is sent (submit), and
   the bottom key sends `ESC` (interrupt).
4. **Given** the preset, **When** the knob is pressed, **Then** `CTRL+P` opens the command palette.
5. **Given** the preset, **When** the knob is rotated counter-clockwise, **Then** a new session is
   requested through `CTRL+X` then `N`; clockwise sends `CTRL+X` then `C` (compact).

### User Story 2 - Separate profiles for the CLI and the desktop app (Priority: P1)

OpenCode exists in two forms with different window identity, so each gets its own profile. The
launcher activates the matching profile before starting the tool.

**Why this priority**: one profile cannot cover a terminal window (role) and an Electron window
(WM class) at once; the user would otherwise rebind keys when switching forms.

**Independent Test**: run `vibetool-opencode` and `vibetool-opencode-desktop`, confirm the active
profile changes to `opencode` / `opencode-desktop` and the terminal role / WM class match.

**Acceptance Scenarios**:

1. **Given** OpenCode and GNOME Terminal installed, **When** `vibetool-opencode` runs, **Then** a
   terminal opens with `--role=vibetool-opencode`, and the daemon switches to the `opencode` profile.
2. **Given** the desktop app installed, **When** `vibetool-opencode-desktop` runs, **Then**
   `/opt/OpenCode/ai.opencode` starts and the daemon switches to `opencode-desktop`.
3. **Given** a tool or the desktop binary missing, **When** the launcher runs, **Then** it reports
   the problem instead of opening an empty window.
4. **Given** the menu, **When** it is opened, **Then** “OpenCode (VibeTool)” and
   “OpenCode Desktop (VibeTool)” entries exist.
5. **Given** no daemon running, **When** a launcher runs, **Then** the tool still starts (profile
   activation is best effort).

### User Story 3 - Automatic profile switching (Priority: P3)

“Add CLI follow” adds both OpenCode profiles and their window rules alongside Codex and Claude.

**Why this priority**: convenience; the manual binding works without it.

**Independent Test**: click the follow setup action and inspect the created profiles and rules.

**Acceptance Scenarios**:

1. **Given** a configuration without OpenCode, **When** the CLI follow setup runs, **Then** the
   `opencode` and `opencode-desktop` profiles are added, plus a role rule `vibetool-opencode` and a
   class rule `ai.opencode.desktop`.
2. **Given** existing OpenCode profiles, **When** setup runs again, **Then** nothing is overwritten
   and no duplicate rules appear.

### Edge Cases

- Applying the preset must not replace the currently active profile (same rule as other presets).
- The preset must validate against the schema (single binding for held actions, rotation
  single-only).
- If OpenCode changes its keymap, the preset remains editable; defaults are not enforced.
- A machine without GNOME Terminal keeps the preset; only launching degrades.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The preset catalog MUST include `opencode` with a localized name and description.
- **FR-002**: The preset MUST bind: top = built-in voice push-to-talk (offline via
  whisper/sherpa/Vosk; fcitx5-vinput users may switch it to a held `RIGHTALT`); middle = `ENTER`; bottom = `ESC`;
  knob press = `CTRL+P`. Rotation MUST run commands rather than arrows: counter-clockwise = new
  session (`leader n`) and clockwise = compact session (`leader c`) as two-step macros.
- **FR-003**: The preset MUST pass the same validation as the other presets and MUST NOT change the
  active profile when fetched.
- **FR-004**: A launcher MUST start OpenCode in a terminal with the fixed role
  `vibetool-opencode`, resolving the binary from `PATH` and the usual home directories.
- **FR-005**: The launcher MUST fail with a clear message when OpenCode or GNOME Terminal is absent.
- **FR-006**: The package MUST install the wrapper and a desktop entry “OpenCode (VibeTool)”.
- **FR-007**: The CLI-follow setup MUST add both OpenCode profiles (CLI and desktop) and a role
  rule for the terminal, idempotently.
- **FR-008**: Profile and rule limits MUST count OpenCode like the other CLI presets.
- **FR-009**: All new user-visible strings MUST exist in `zh`, `en` and `ru` catalogs.
- **FR-010**: A second launcher MUST open the OpenCode desktop app (`ai.opencode`, WM class
  `ai.opencode.desktop`) when installed, and MUST report a clear error when it is not.
- **FR-011**: The CLI-follow setup MUST add a window-class rule for the desktop app and MUST NOT
  duplicate it on repeat.
- **FR-012**: The catalog MUST expose two profiles — `opencode` (CLI) and `opencode-desktop` — with
  independent ids. The terminal profile uses the TUI leader; the desktop profile MUST use the app's
  own actions because the desktop app has no leader. The knob opens a new session through the
  `opencode://new-session` deep link in the stdio helper: the app's `Ctrl+T`/`Ctrl+N` tab shortcut
  is not registered on Linux (the menu accelerator is macOS-only) and its matcher compares
  `event.key`, so a Latin shortcut does not fire under a Russian layout. Clockwise
  rotation selects the previous session (`Alt+Up`) and counter-clockwise the next one
  (`Alt+Down`), and holding the bottom
  key compacts through the stdio helper (the app has no compact keybind).
- **FR-013**: Each launcher MUST activate its profile through `POST /api/profile` (best effort,
  never blocking the launch).
- **FR-014**: `POST /api/profile` MUST validate the id, switch the active profile for the session
  without rewriting `config.json`, and report an unknown id as 400.
- **FR-015**: CLI launchers MUST resolve their binaries through `PATH` first and then
  `~/.opencode/bin`, `~/.local/bin`, `~/.npm-global/bin`, `~/.cargo/bin`, so a desktop-session
  `PATH` that omits the OpenCode installer directory still opens the TUI.

### Key Entities

- **Preset**: id `opencode`, description, profile with four layers.
- **CLI launcher**: tool `opencode`, role `vibetool-opencode`, binary resolution order.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: `/api/presets` returns `opencode` and `opencode-desktop`, each with the six expected
  bindings.
- **SC-002**: Existing preset, validation and catalog tests pass unchanged.
- **SC-003**: `vibetool-opencode` opens a terminal with the fixed role in 100% of attempts on a
  machine with the tool installed.
- **SC-004**: Applying the OpenCode preset twice produces no duplicate rules or profiles.
- **SC-005**: No Chinese or English leftovers appear in the Russian UI for the new strings.
- **SC-006**: Launchers activate `opencode` / `opencode-desktop` respectively, and the profile
  switch survives only the session (the config file is unchanged).

## Verification Record

### 2026-12-03 — desktop profile confirmed on the deck

- Knob press opens a new session through the app's public deep link
  `opencode://new-session?directory=<folder>` (helper operation `session.new-ui`); neither the
  application files nor its keymaps are modified.
- Clockwise rotation selects the previous session (`Alt+Up`), counter-clockwise the next
  (`Alt+Down`). This is the direction the owner asked for after trying the reverse.
- One detent moves one session: `gestures.pulse_ms` is 80 ms, the first pulse starts the quiet
  window, and the rest of the burst collapses into one action.
- Top key is push-to-talk voice, middle is Enter, bottom is Esc, bottom hold compacts.
- The terminal launcher (`OpenCode (VibeTool)`) resolves `~/.opencode/bin/opencode` even when the
  GNOME session `PATH` omits it; verified with a stripped environment (only `/usr/bin` in `PATH`).
- The owner confirmed the rotation, the knob press and the microphone on the physical deck.

### Rollback

Everything below can be undone without rebuilding the package:

1. **Gesture window** — Settings → gesture windows → move the pulse slider back to 200 ms, or set
   `gestures.pulse_ms` in `~/.config/vibetool/config.json`.
2. **Bindings** — edit the `opencode-desktop` profile in the UI: knob single back to shortcut
   `CTRL+N`, counter-clockwise back to `Alt+Up`, clockwise back to `Alt+Down`. Applying the
   “OpenCode Desktop” preset from Settings restores the shipped defaults instead.
3. **Package** — earlier builds stay in `dist/`: `vibetool_0.6.10_all.deb` is the build before the
   deep-link and direction changes; `sudo apt install ./dist/vibetool_0.6.10_all.deb` returns to it.
   Every save also keeps `~/.config/vibetool/config.json.bak`.

## Assumptions

- OpenCode's defaults are taken from its published keybinds: `ENTER` submits, `ESC` interrupts,
  `CTRL+P` opens the command palette, arrows move through history.
- Voice uses the existing push-to-talk path; the preset binds `RIGHTALT` like Codex/Claude.
- The preset is a starting point; users may edit any binding afterwards.
- `leader` is `Ctrl+X` by default; users who remap it must adjust the rotation macros. The desktop
  app has no leader; its letter shortcuts match `event.key`, so `Ctrl+T`/`Ctrl+N` do not fire under
  a Russian layout, and its menu accelerator exists only on macOS. The preset therefore uses arrow
  shortcuts for rotation and the public `opencode://new-session` deep link for the knob.
- Plugin/stdio integration with the OpenCode API is out of scope for this feature and tracked
  separately.
