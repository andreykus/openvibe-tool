# Feature Specification: Per-Application Profiles (Follow)

**Feature Branch**: `main` (pre-existing feature, migrated)

**Created**: 2026-12-02

**Status**: migrated

**Input**: Reverse-engineered from `vibetool/follow.py`, `vibetool/applications.py`,
`vibetool/cli_terminal.py`, `web/follow.mjs`, runtime follow loop, and `tests/test_follow.py`,
`tests/test_workspace.py`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Switch profile with the focused window (Priority: P1)

A user binds "Codex CLI" to a profile; when that window is focused the deck uses those keys, and
switching away restores the default layout.

**Why this priority**: one physical device, many contexts — this is what makes the deck ergonomic.

**Independent Test**: `test_follow_switch_return_default_and_release_held_without_disk_writes`.

**Acceptance Scenarios**:

1. **Given** auto-follow enabled with a rule for a window class, **When** that window becomes
   active, **Then** the runtime selects the rule's profile and layer without writing the config
   file.
2. **Given** a non-matching window, **When** it becomes active, **Then** the default profile and
   layer from `auto_follow` are selected.
3. **Given** a held shortcut from the previous profile, **When** the selection changes, **Then**
   held keys and pending gestures are released before the new profile consumes edges.
4. **Given** the rule window loses focus, **When** the next observation runs, **Then** the default
   selection is restored and `state_changed` is published once.

### User Story 2 - First matching rule wins (Priority: P1)

Rules are ordered; class matches exactly or as a dot-separated component; title is a case-insensitive
substring; role is exact.

**Why this priority**: predictable matching is the difference between a helpful feature and a
mystery.

**Independent Test**: `test_rule_matches_class_title_role_and_first_rule_wins`.

**Acceptance Scenarios**:

1. **Given** rules `[generic, specific]` both matching, **When** matched, **Then** `generic` wins
   (first in list order).
2. **Given** rule class `code` and window class `code.Code`, **When** matched, **Then** the class
   matches as a component.
3. **Given** an empty title in the rule, **When** matched, **Then** title is not a constraint.
4. **Given** a rule with no class, no title and no role, **When** validated, **Then** the config is
   rejected.

### User Story 3 - Read windows without touching them (Priority: P1)

The daemon reads `WM_CLASS`, `_NET_WM_NAME`, `WM_NAME` and `WM_WINDOW_ROLE` with `xprop` and never
activates, focuses or inspects window content.

**Why this priority**: this is a privacy boundary, not an implementation detail.

**Independent Test**: `test_xprop_unicode_properties_and_no_active_window`.

**Acceptance Scenarios**:

1. **Given** a window with quoted, unicode, escaped properties, **When** read, **Then** values are
   unescaped via `json.loads` with a fallback, title capped at 512 and role at 256 characters.
2. **Given** `_NET_ACTIVE_WINDOW` of `0x0`, **When** queried, **Then** an empty window record is
   returned instead of an error.
3. **Given** a window that closes during enumeration, **When** listing, **Then** the entry is
   skipped and the rest of the list is returned (≤128 windows).
4. **Given** a non-X11 session, **When** availability is checked, **Then** it reports
   "auto-follow currently supports X11" and the UI disables the feature rather than failing.

### User Story 4 - Launch applications and CLI tools (Priority: P2)

The UI lists .desktop applications and can focus an existing window (X11) or launch a process;
Codex/Claude presets launch a terminal with a stable role.

**Why this priority**: convenience around the profile feature, not core.

**Independent Test**: `test_application_discovery_quoting_hidden_and_field_codes`,
`test_application_focus_matches_window_class_without_executing_shell`,
`test_cli_launcher_uses_fixed_role_and_argv`.

**Acceptance Scenarios**:

1. **Given** `.desktop` entries, **When** enumerated, **Then** only `Type=Application` entries
   without `Hidden`/`NoDisplay` are returned, deduplicated by relative path, sorted by name, capped
   at 256.
2. **Given** `Exec` containing `%c`, `%k`, `%i` and `%f/%u`, **When** parsed, **Then** the first
   three are substituted and the file/URL codes dropped; unsupported field codes raise.
3. **Given** `Terminal=true`, **When** parsed, **Then** `x-terminal-emulator -e` is prefixed, and
   the entry is skipped if no terminal exists.
4. **Given** `gtk-launch` present, **When** listing, **Then** `argv` becomes
   `gtk-launch <id>` (desktop activation and DBus), keeping the parsed argv otherwise.
5. **Given** a CLI tool launch, **When** requested, **Then** `gnome-terminal --window --role=<role>
   --title=<name> --working-directory=<dir> -- <command>` runs, so the window can be matched even
   if the CLI rewrites its title.
6. **Given** `wm_class` on X11 with `wmctrl`, **When** focusing, **Then** `wmctrl -lx` finds a
   matching class and `wmctrl -ia` activates it; otherwise focus returns `False` and the caller
   launches the process.

### User Story 5 - The loop is cheap and non-destructive (Priority: P2)

Observation runs every 0.4 s, only when enabled and available, and never persists an automatic
switch.

**Why this priority**: polling must not stress `xprop` or the config file.

**Independent Test**: `test_follow_switch_return_default_and_release_held_without_disk_writes`.

**Acceptance Scenarios**:

1. **Given** auto-follow disabled, **When** the loop ticks, **Then** no `xprop` call is made.
2. **Given** an observation, **When** the window id, rule, target and availability are unchanged,
   **Then** nothing is published.
3. **Given** a manual profile change while following, **When** the next observation runs, **Then**
   the observation overrides it (follow selection is runtime-only).
4. **Given** an `xprop` failure, **When** the loop observes it, **Then** availability becomes false
   with a localized error and the last selection stays.

### Edge Cases

- Window ids must match `0x[0-9a-fA-F]+`; anything else raises `ValueError`.
- `xprop` runs with a 0.5 s timeout and errors are converted to `OSError`.
- A config edit disables follow selection immediately (`follow_selection` reset on save).
- Follow rules require an existing profile and a layer 0–3 (validated in the config feature).
- Simulation mode does not change follow behavior; the loop still observes the session.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Auto-follow MUST be implementable only through X11 tools (`xprop`, `wmctrl`) and MUST
  report unavailability elsewhere with a reason.
- **FR-002**: The daemon MUST read window properties read-only and MUST NOT activate, focus or
  inspect window contents.
- **FR-003**: Window identity MUST be validated against `0x[0-9a-fA-F]+`; properties MUST be parsed
  from quoted xprop output with unescaping.
- **FR-004**: `windows()` MUST cap enumeration at 128 windows and skip windows that close mid-scan.
- **FR-005**: Rule matching MUST be first-match-wins with case-insensitive class (exact or
  dot-component), title substring and exact role.
- **FR-006**: A rule MUST require at least one of class/title/role, an existing profile and a valid
  layer (validated in config).
- **FR-007**: The follow loop MUST poll every ~0.4 s, only when enabled and available, and MUST
  publish `state_changed` only when the selection or status actually changes.
- **FR-008**: Selection changes MUST cancel held keys and pending gestures before switching.
- **FR-009**: Automatic selection MUST NOT be written to the configuration file.
- **FR-010**: Application discovery MUST parse freedesktop `.desktop` files without executing
  `Exec` contents, handle `%c/%k/%i`, drop `%f/%F/%u/%U`, reject unsupported field codes, and
  honour `Terminal=true` via `x-terminal-emulator -e`.
- **FR-011**: Discovery MUST skip `Hidden`/`NoDisplay` entries, deduplicate by relative path, sort
  by name and cap at 256 entries.
- **FR-012**: When `gtk-launch` is available, discovery MUST return `gtk-launch <id>` as `argv`.
- **FR-013**: `focus_application` MUST work only on X11 with `wmctrl`, match class exactly or as a
  dot component, and return `False` otherwise.
- **FR-014**: CLI launch MUST support only `codex` and `claude`, resolve binaries from `PATH` and
  the `~/.local/bin`, `.npm-global/bin`, `.cargo/bin` fallbacks, and require GNOME Terminal.
- **FR-015**: CLI launch MUST set a stable `--role` and `--title` so window matching survives title
  changes, with a 3 s timeout.
- **FR-016**: A save MUST reset the follow selection and identity so the daemon returns to the
  persisted profile until the next observation.

### Key Entities

- **Window record**: `id`, `wm_class` (dot-joined `WM_CLASS`), `title`, `role`.
- **Follow rule**: `id`, `name`, `wm_class`, `title`, `role`, `profile`, `layer`.
- **Follow status**: `enabled`, `available`, `error`, `window`, `rule`.
- **Application entry**: `id`, `name`, `argv`, `wm_class`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Switching to a bound window selects its profile/layer and back returns to the
  default, with no write to the config file (tested).
- **SC-002**: Held shortcuts are released on every selection change (tested).
- **SC-003**: First-match rule ordering is honored across class/title/role combinations (tested).
- **SC-004**: Unicode and escaped xprop values are decoded correctly; `0x0` yields an empty record
  (tested).
- **SC-005**: On non-X11 the feature reports unavailable and makes no subprocess calls.
- **SC-006**: Discovery returns sorted, deduplicated entries and never executes `Exec` (tested).
- **SC-007**: CLI launch uses a fixed role and exact argv (tested).
- **SC-008**: Repeated identical observations publish no events.

## Assumptions

- The session is X11 for this feature; Wayland has no portable equivalent and is documented as
  unsupported rather than partially implemented.
- `xprop`, `wmctrl`, `gtk-launch` and `x-terminal-emulator` are optional system tools; absence
  degrades the feature, it does not break the daemon.
- GNOME Terminal is assumed for CLI presets; other terminals are out of scope.
- Window titles change frequently, hence class/role-based matching is preferred and documented.
- `.desktop` files are untrusted input: parsing must never execute their contents.
