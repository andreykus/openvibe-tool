# Feature Specification: Configuration, Profiles & Presets

**Feature Branch**: `main` (pre-existing feature, migrated)

**Created**: 2026-12-02

**Status**: migrated

**Input**: Reverse-engineered from `vibetool/config.py`, `vibetool/presets.py`, `web/model.mjs`
(client mirror) and their tests.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A configuration that always loads (Priority: P1)

On first start the daemon writes a working default; on later starts it loads the user's JSON,
rejects anything invalid, and never destroys a file it could not parse.

**Why this priority**: without a config there is no device mapping, no bindings, nothing.

**Independent Test**: `ConfigTests` (default, invalid existing file preserved, version
migration).

**Acceptance Scenarios**:

1. **Given** no configuration file, **When** the daemon starts, **Then** it uses
   `default_config()` (version 1, profile `default`, 4 layers, AU05 key mapping, gestures
   250/500 ms).
2. **Given** a file that fails validation, **When** loading, **Then** the store keeps the
   default in memory, sets `error`, and does not rewrite the file.
3. **Given** a version 0 file, **When** loaded, **Then** `migrate()` upgrades it to version 1,
   merges missing `voice`/`device`/`gestures` keys, adds `auto_follow`, then validates.
4. **Given** a version 1 file without `auto_follow`, **When** loaded, **Then** default follow
   settings are added for the current active profile.

### User Story 2 - Safe, atomic saves (Priority: P1)

Saving writes to a temporary file, fsyncs, keeps one `.bak`, and replaces atomically.

**Why this priority**: a crash mid-write must not brick the user's key layout.

**Independent Test**: `test_atomic_save_and_backup`.

**Acceptance Scenarios**:

1. **Given** an existing file, **When** saving, **Then** a `0600` `.bak` copy is kept and the
   new content replaces the original in one `os.replace`.
2. **Given** a save, **When** it completes, **Then** the parent directory is fsynced and the
   temporary file is removed on any path (success or failure).
3. **Given** a directory that does not exist, **When** saving, **Then** it is created with mode
   `0700`.

### User Story 3 - A validated binding model (Priority: P1)

Every action, control, trigger and reference is validated before it can run, so an invalid
binding is reported once instead of failing at press time.

**Why this priority**: the UI and hand-edited JSON share one schema; validation is the only
guard.

**Independent Test**: `ConfigTests` negative cases plus `validate_action` unit coverage.

**Acceptance Scenarios**:

1. **Given** an action of unknown type, **When** validated, **Then** `Unknown action type` is
   raised.
2. **Given** a rotation binding with a `double` or `hold` trigger, **When** validated, **Then**
   it is rejected (rotation supports `single` only).
3. **Given** a `momentary_layer`, PTT `voice`, or `hold` shortcut mixed with other triggers on
   the same control, **When** validated, **Then** it is rejected.
4. **Given** a macro that nests another macro, or a macro step of type `voice`,
   `momentary_layer`, `inherit`, **When** validated, **Then** it is rejected.
5. **Given** a `profile` action or library macro referencing a non-existent profile, **When**
   validated, **Then** it is rejected.
6. **Given** a website URL that is not absolute HTTP(S), or contains whitespace, control
   characters or a backslash, **When** validated, **Then** it is rejected.

### User Story 4 - Credentials never live in the config (Priority: P1)

API keys are referenced by environment variable name; the JSON schema has no place for a
secret.

**Why this priority**: configs get exported and pasted into issues.

**Independent Test**: `test_reject_credentials_and_bad_urls`.

**Acceptance Scenarios**:

1. **Given** a `voice.api_key` field, **When** validated, **Then** validation fails.
2. **Given** `api_key_env` that is not a valid environment variable name, **When** validated,
   **Then** validation fails.
3. **Given** an API URL with credentials, query string or fragment, or plain HTTP to a
   non-loopback host, **When** validated, **Then** validation fails.

### User Story 5 - Profiles, layers and inheritance (Priority: P2)

A user keeps up to 32 profiles, each with exactly four layers; uninhabited bindings inherit
from lower layers.

**Why this priority**: layout organization, not core operation.

**Independent Test**: `model.test.mjs` profile/layer cases and `ConfigTests` limits.

**Acceptance Scenarios**:

1. **Given** a profile with fewer or more than four layers, **When** validated, **Then** it is
   rejected.
2. **Given** a binding of type `inherit` on layer 0, **When** resolved at runtime, **Then** it
   becomes `none` (nothing below to inherit).
3. **Given** a binding of type `inherit` on layer 2, **When** resolved, **Then** the nearest
   lower layer with a binding wins.

### User Story 6 - Presets (Priority: P2)

Five built-in presets are offered as starting points and never overwrite the active profile
silently.

**Why this priority**: onboarding convenience.

**Independent Test**: `test_presets_validate_without_replacing_active_profile`.

**Acceptance Scenarios**:

1. **Given** the preset catalog, **When** requested, **Then** it contains
   `workbuddy-default`, `workbuddy-dispatch`, `workbuddy-multitask`, `codex-cli`,
   `claude-code`, each with a description and a valid profile body.
2. **Given** the CLI presets, **When** inspected, **Then** the top key is a held `RIGHTALT`
   shortcut and the knob maps to `CTRL+R` (Codex) or `CTRL+O` (Claude).
3. **Given** a returned preset, **When** the caller modifies it, **Then** the catalog is
   unaffected (deep copies).

### User Story 7 - The client mirror stays honest (Priority: P2)

The browser validates and edits the same model (`web/model.mjs`) as the daemon.

**Why this priority**: constitution Principle III; two implementations of one schema.

**Independent Test**: `tests/model.test.mjs` (defaults, inheritance, macros, shortcuts,
rotation) plus daemon-side validation of the same shapes.

**Acceptance Scenarios**:

1. **Given** each editable action type, **When** a default is created in `model.mjs`,
   **Then** it serializes and round-trips unchanged.
2. **Given** a binding edit in the browser, **When** it is saved, **Then** the daemon accepts
   it without modification (same defaults and constraints).
3. **Given** an invalid shortcut string entered in the browser, **When** validated client-side,
   **Then** it is rejected before the PUT.

### Edge Cases

- Control names outside `top/middle/bottom/knob/cw/ccw` are rejected.
- Trigger names outside `single/double/hold` are rejected.
- `device.grab` must be `true`; the daemon refuses to run without the exclusive grab.
- Input mapping is capped at 128 entries; unmapped signatures are ignored.
- Library is capped at 16 applications and 16 macros, with unique ids across both.
- `auto_follow.rules` is capped at 64 and each rule needs at least one of class/title/role.
- Gesture windows are clamped: `double_ms` 100–1000, `hold_ms` 200–3000, `pulse_ms` 50–1000.
  `pulse_ms` is the quiet window that collapses one encoder detent's wheel burst into one
  action (default 80 ms); it is a device-wide gesture setting, not a profile binding.
- Text and shell payloads are capped at 64 KiB; a NUL byte anywhere is invalid.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The configuration MUST carry `version` (currently 1) and be rejected on any other
  value.
- **FR-002**: The daemon MUST create `default_config()` when no file exists and MUST NOT write
  the file until the user saves.
- **FR-003**: Loading MUST validate; on failure the store MUST expose the error, keep defaults
  in memory, and leave the file untouched.
- **FR-004**: `migrate()` MUST upgrade version 0 to 1, fill missing `voice`/`device`/`gestures`
  keys from defaults, add `auto_follow` when absent, and validate the result.
- **FR-005**: Saving MUST be atomic: temp file → fsync → `.bak` (mode 0600) → `os.replace` →
  directory fsync.
- **FR-006**: The schema MUST allow 1–32 profiles with exactly four layers each; controls are
  the six documented ones; triggers are `single`/`double`/`hold`.
- **FR-007**: Rotation controls MUST accept only `single`.
- **FR-008**: `momentary_layer`, PTT `voice` and `mode: hold` shortcuts MUST be the only binding
  on their control.
- **FR-009**: Held shortcuts MUST NOT repeat and MUST NOT appear inside macros.
- **FR-010**: Macros MUST be flat (no nesting), ≤100 steps, delays 0–30000 ms, and MUST reject
  edge action types (`voice`, `momentary_layer`, `inherit`).
- **FR-011**: Every profile reference (action, library macro, follow rule) MUST resolve to an
  existing profile.
- **FR-012**: Website URLs MUST be absolute HTTP(S) without whitespace, control characters or
  backslashes; application actions MUST carry a non-empty `argv` of validated strings (≤128).
- **FR-013**: Credentials MUST be referenced only through `voice.api_key_env` (valid identifier);
  an `api_key` field MUST be rejected; API URLs MUST be HTTPS or loopback HTTP with no
  credentials, query or fragment.
- **FR-014**: `auto_follow` MUST have exactly the keys `enabled`, `default_profile`,
  `default_layer`, `rules`, with ≤64 rules requiring class, title or role.
- **FR-015**: Gesture windows MUST be validated in their ranges; `device.grab` MUST be `true`;
  `device.input_mode` MUST be `standard` or `vendor`.
- **FR-016**: The action library MUST hold at most 16 applications and 16 macros with unique
  non-empty ids and matching action categories.
- **FR-017**: Presets MUST be returned as deep copies containing only valid profiles.
- **FR-018**: The settings page MUST expose `gestures.pulse_ms` (50–1000) and `gestures.hold_ms`
  (200–3000) as sliders beside the double-press threshold; changing either MUST mark the draft
  dirty and apply on save like the other gesture windows.

### Key Entities

- **Config**: `version`, `active_profile`, `active_layer`, `profiles`, `auto_follow`,
  `gestures`, `device`, `voice`, optional `library`.
- **Profile**: `name` + exactly four layers.
- **Layer**: `name` + bindings per control, each with up to three triggers.
- **Action**: one of 14 types with type-specific fields.
- **Preset**: `description` + `profile` body (not a full config).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A default config validates and round-trips through save → load unchanged.
- **SC-002**: An invalid file leaves both the file bytes and the in-memory defaults unchanged
  (asserted by test).
- **SC-003**: A save produces a `0600` backup and leaves no temporary files, even when the
  replace fails.
- **SC-004**: Every rejection class listed in FR-006…FR-016 has a test asserting the error.
- **SC-005**: Version 0 configurations migrate without losing existing profiles or bindings.
- **SC-006**: All five presets validate as profiles and the catalog returns fresh copies.
- **SC-007**: The web model's defaults and constraints match the Python validator for every
  action type exercised by `tests/model.test.mjs`.
- **SC-008**: No secret can be stored in the JSON: attempts fail validation with a clear message.

## Assumptions

- A single JSON file is the only persistence; there is no database and no per-profile file.
- Users may hand-edit the JSON; the daemon is the authority and reports errors instead of
  silently repairing.
- The browser mirror is maintained by hand; there is no code generation between Python and JS
  (see gap in `tasks.md` — no automated drift check).
- Binding count and profile count limits are product choices, not hardware constraints.
- Presets come from reverse-engineered Studio profiles; their key choices are conventional, not
  derived from firmware.
