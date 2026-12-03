# Implementation Plan: OpenCode Preset

**Branch**: `main` | **Date**: 2026-12-02 | **Spec**: `specs/002-opencode-preset/spec.md`

**Input**: Existing preset and CLI-launcher implementation, extended to the OpenCode terminal and
desktop app.

**Design artifacts**: [research.md](research.md) · [data-model.md](data-model.md) ·
[contracts/opencode-integration.md](contracts/opencode-integration.md) ·
[quickstart.md](quickstart.md).

## Summary

Add OpenCode as two first-class profiles — `opencode` for the terminal (window role) and
`opencode-desktop` for the Electron app (WM class) — with one shared binding layout, two launchers
that activate their profile through `POST /api/profile`, desktop entries, and inclusion in the “add
CLI follow” setup. No new runtime dependency; the work mirrors the Codex/Claude path.

## Technical Context

**Language/Version**: Python 3.8+ (stdlib), ES modules

**Primary Dependencies**: none added; the launcher execs `opencode` (installed by the user) inside
`gnome-terminal`, exactly like `vibetool-codex`.

**Storage**: profile and follow rule live in `config.json`; no schema change (existing fields).

**Testing**: `tests/test_presets_hardware.py` (catalog validation), `tests/test_follow.py`
(CLI presets, launcher argv), new assertions for `opencode`, `tests/i18n.test.mjs` (catalog parity).

**Constraints**: preset MUST validate (held action on one control, rotation single-only); launcher
MUST set `--role=vibetool-opencode`; strings MUST exist in three locales.

**Scale/Scope**: ~40 lines across `presets.py`, `cli_terminal.py`, two packaging files, three web
files and the catalogs.

## Constitution Check

*GATE: evaluated against v1.1.0.*

- **I. Standard Library Only** — PASS: no dependency, the tool is an external binary like `codex`.
- **II. Layered Device Pipeline** — PASS: `presets.py` stays a data module; `cli_terminal.py` is a
  launcher leaf.
- **III. Single Config Schema** — PASS: no new fields; the preset uses existing action types.
- **IV. Device Compatibility Evidence** — N/A.
- **V. Tests and Package Build** — PASS: preset validation, launcher role and catalog parity are
  covered by existing tests plus new assertions; `build-deb.sh` installs the wrapper.

## Project Structure

### Documentation (this feature)

```text
specs/002-opencode-preset/
├── spec.md
├── plan.md
├── tasks.md
└── checklists/requirements.md
```

### Source Code (repository root)

```text
vibetool/presets.py        # opencode preset (name/description keys + bindings)
vibetool/cli_terminal.py   # TOOLS["opencode"]
packaging/vibetool-opencode, packaging/vibetool-opencode.desktop
scripts/build-deb.sh      # install wrapper and desktop entry
web/app.js                # limits and “add CLI follow” loop include opencode
web/follow.mjs            # launch button wiring
web/scenes.mjs, web/index.html  # preset symbol, launch button
locales/{zh,en,ru}.json   # preset.opencode.*, preset.label.command_palette, ui.launch_opencode
tests/test_presets_hardware.py, tests/test_follow.py  # assertions
```

## Key Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 | Knob press = `CTRL+P` | OpenCode's command palette binding; most useful single action |
| 2 | Rotation = `DOWN`/`UP` | Matches the other CLI presets and the history navigation |
| 3 | Same held `RIGHTALT` voice binding | One mental model across Codex, Claude and OpenCode |
| 4 | Role `vibetool-opencode` | Window identity survives TUI title changes |
| 5 | Include in “add CLI follow” | Otherwise the profile exists but never activates |

## Complexity Tracking

No violations. Risk is limited to the launcher (external binary) and is covered by the argv test.
