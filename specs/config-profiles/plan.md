# Implementation Plan: Configuration, Profiles & Presets

**Branch**: `main` (migrated) | **Date**: 2026-12-02 | **Spec**: `specs/config-profiles/spec.md`

**Input**: Existing implementation in `vibetool/config.py`, `vibetool/presets.py`,
`web/model.mjs`, reverse-engineered.

## Summary

One JSON document at `$XDG_CONFIG_HOME/vibetool/config.json`, validated by a hand-written
validator, migrated from version 0, and mirrored in the browser by `web/model.mjs`. Presets are
generated in Python from a small table and deep-copied, so the catalog cannot be mutated by a
caller.

## Technical Context

**Language/Version**: Python 3.8+ / ES modules (no build step)

**Primary Dependencies**: stdlib — `json`, `os`, `tempfile`, `shutil`, `re`, `copy`,
`urllib.parse`, `pathlib`. Client mirror has no dependencies.

**Storage**: single JSON file, mode inherited from umask; parent directory created `0700`; one
`.bak` copy `0600`.

**Testing**: `tests/test_core.py::ConfigTests`, `tests/test_presets_hardware.py`,
`tests/model.test.mjs`, `tests/test_workspace.py` (library), `tests/test_follow.py` (migration
and follow section), `tests/test_runtime_api.py` (save/export/import).

**Constraints**: no secrets in JSON; failure never rewrites the user's file; schema shared with
the browser by convention, not by code generation.

**Scale/Scope**: `config.py` 331 lines, `presets.py` 44, `web/model.mjs` 213, ~450 lines of
related tests.

## Constitution Check

*GATE: evaluated against v1.0.0.*

- **I. Standard Library Only** — PASS: no third-party imports on either side.
- **II. Layered Device Pipeline** — PASS: `config.py` imports nothing internal except a lazy
  `from .follow import default_settings` inside `migrate()`; `presets.py` imports `CONTROLS` only.
- **III. Single Config Schema, Mirrored on the Client** — **This is the principle's home.**
  Implemented by duplication (`validate()` and `model.mjs`); the constitution requires changes to
  touch both. No automated drift check exists — recorded as the feature's main gap.
- **IV. Device Compatibility Evidence** — N/A.
- **V. Tests and Package Build** — PARTIAL: defaults, atomic save, invalid-file preservation,
  migration, credential rejection and preset validity are covered; numeric limits
  (32 profiles / 64 rules / 16 library items), `.bak` failure paths and Python↔JS parity are not.

## Project Structure

### Documentation (this feature)

```text
specs/config-profiles/
├── spec.md
├── plan.md
└── tasks.md
```

### Source Code (repository root)

```text
vibetool/
├── config.py    # constants, default_config, validate_action, validate, migrate, ConfigStore
├── presets.py   # five presets, deep-copied
└── follow.py    # default_settings() used by migrate() (lazy import)

web/
└── model.mjs    # client-side schema mirror: defaults, validation, inheritance, macros

tests/
├── test_core.py             # ConfigTests
├── test_presets_hardware.py # presets validate, do not replace active profile
├── model.test.mjs           # web model round-trips
├── test_workspace.py        # library items
├── test_follow.py           # migration + follow rules validation
└── test_runtime_api.py      # save / export / import through the API
```

## Phase 1 — Schema and defaults (implemented)

1. Constants: `VERSION = 1`, six `CONTROLS`, three `TRIGGERS`, fourteen `ACTION_TYPES`.
2. `default_config()`: four layers; layer 0 defaults to voice PTT on top, voice confirm/cancel on
   middle/bottom, mute/up/down on knob/cw/ccw; AU05 keyboard signatures mapped to controls;
   gestures 250/500 ms; voice backend `command` with `VIBETOOL_API_KEY` env reference.
3. `_string()` helper enforces type, length and absence of NUL.

## Phase 2 — Validation (implemented)

4. `validate_action()` per type: shortcut parsing via `parse_shortcut`, website URL parsing,
   application argv, layer/profile/macro/voice constraints, recursion depth guard.
5. `validate()` for the document: version, profiles (1–32, four layers each), controls/triggers,
   rotation `single`-only, hold/momentary/PTT exclusivity, profile references, library (16+16,
   unique ids), follow rules (≤64, at least one matcher), gestures ranges, device (`grab` true,
   input mode, mapping ≤128), voice (backend enum, HTTPS/loopback URL, env-var-only credentials,
   no unknown keys, timeouts).
6. Credentials: `api_key` explicitly rejected; `api_key_env` must match
   `[A-Za-z_][A-Za-z0-9_]*`.

## Phase 3 — Persistence, migration, presets (implemented)

7. `migrate()`: deep copy, version 0 → 1 with merged defaults, add `auto_follow`, then validate.
8. `ConfigStore.__init__`: load, migrate, record `error` on failure without touching the file.
9. `ConfigStore.save()`: validate → `mkdir 0700` → `mkstemp` → write → fsync → `.bak` (0600)
   → `os.replace` → directory fsync → cleanup temp on all paths.
10. `presets()`: three WorkBuddy profiles plus `codex-cli`/`claude-code` derived from the default
    WorkBuddy layers with held `RIGHTALT` voice and tool-specific knob shortcuts.

## Key Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 | Hand-written validator instead of a schema library | Stdlib-only rule; messages stay product-specific |
| 2 | Validate before migrate-merge on load, validate after merge | A merged document must still be checked; an invalid file must not be rewritten |
| 3 | `.bak` copy rather than rename | The user keeps the previous good file even if the new one is rejected later |
| 4 | Reject unknown `voice` keys | Prevents smuggling secrets or dead settings into the document |
| 5 | Env-var indirection for API keys | Exports and issue reports contain the JSON verbatim |
| 6 | Client mirror maintained by hand | No build step and no generated code in this project; the constitution requires both sides to change together |
| 7 | Presets deep-copied | Callers (UI, tests) mutate results; the catalog must stay pristine |
| 8 | Numeric caps (32/64/16) | Bound memory and UI rendering cost without limiting realistic use |

## Complexity Tracking

| Item | Status | Notes |
|------|--------|-------|
| Python ↔ JavaScript schema parity | **Untested** | No test compares `validate()` with `model.mjs`; drift is the stated risk of Principle III |
| Numeric limits (32 profiles, 64 rules, 16+16 library) | **Untested** | Boundary cases absent from `ConfigTests` |
| `.bak` write failure / disk full | **Untested** | Only the happy path and a rejected-file case exist |
| `migrate()` from version 0 with partially populated sections | **Partially tested** | Version bump tested; per-section merge asserted only indirectly |
| Preset catalog contents | **Partially tested** | Validated as profiles; specific keys/names asserted only for CLI presets in `test_follow.py` |

No constitution violations; the parity gap is the one item that directly weakens Principle III and
is carried into `tasks.md` as the priority follow-up.
