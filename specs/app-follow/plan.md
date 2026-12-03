# Implementation Plan: Per-Application Profiles (Follow)

**Branch**: `main` (migrated) | **Date**: 2026-12-02 | **Spec**: `specs/app-follow/spec.md`

**Input**: Existing implementation in `vibetool/follow.py`, `vibetool/applications.py`,
`vibetool/cli_terminal.py`, runtime follow loop, reverse-engineered.

## Summary

A read-only window observer (X11 `xprop`), a first-match rule engine, and a runtime selection that
is applied in memory only. Two satellite capabilities share the window model: launching
applications from `.desktop` files (without executing their `Exec`) and starting Codex/Claude in a
GNOME Terminal with a stable role.

## Technical Context

**Language/Version**: Python 3.8+ / ES module for the UI editor

**Primary Dependencies**: stdlib (`json`, `re`, `subprocess`, `shutil`, `configparser`, `shlex`,
`pathlib`); external binaries `xprop`, `wmctrl`, `gtk-launch`, `x-terminal-emulator`,
`gnome-terminal`.

**Storage**: none — rules live in `auto_follow` inside the config; the runtime selection is
in-memory only.

**Testing**: `tests/test_follow.py` (7 cases), `tests/test_workspace.py` (discovery and focus),
`tests/test_runtime_api.py::test_window_listing_and_cli_launcher_are_bounded`.

**Constraints**: never activate or inspect window content; never execute `.desktop` `Exec`; 0.5 s
`xprop` timeout; ≤128 windows; ≤64 rules (config).

**Scale/Scope**: `follow.py` 83 lines, `applications.py` 89, `cli_terminal.py` 45, `web/follow.mjs`
~120, ~270 lines of tests.

## Constitution Check

*GATE: evaluated against v1.0.0.*

- **I. Standard Library Only** — PASS: no third-party imports; X11 tooling is invoked as processes.
- **II. Layered Device Pipeline** — PASS: `follow.py` is a pure reader; `runtime.py` owns the
  selection and is the only caller; `applications.py` is imported lazily by `actions.py` and
  `server.py`.
- **III. Single Config Schema** — PASS: `auto_follow` is validated in `config.py` and edited in
  `web/follow.mjs`; automatic switches are explicitly not persisted.
- **IV. Device Compatibility Evidence** — N/A.
- **V. Tests and Package Build** — PARTIAL: rule matching, xprop decoding, selection switching,
  released held keys, discovery parsing, focus matching and CLI argv are covered; the `wmctrl`
  activation path, the 256-entry cap and the polling cadence are not.

## Project Structure

### Documentation (this feature)

```text
specs/app-follow/
├── spec.md
├── plan.md
└── tasks.md
```

### Source Code (repository root)

```text
vibetool/
├── follow.py        # availability, xprop readers, window_info/active_window/windows, match_rule
├── applications.py  # .desktop discovery, focus_application via wmctrl
├── cli_terminal.py  # codex/claude launch with fixed role
└── runtime.py       # _follow_loop (0.4 s), update_follow, selection(), save() reset

web/
└── follow.mjs       # rules editor: window picker, class/title/role, profile/layer

tests/
├── test_follow.py
├── test_workspace.py
└── test_runtime_api.py
```

## Phase 1 — Window observation (implemented)

1. `availability()`: X11 plus `xprop` on `PATH`, otherwise a localized reason.
2. `_query()`: `xprop` with a 0.5 s timeout, `returncode` → `OSError`.
3. `window_info()`: validates the id, parses `WM_CLASS`, `_NET_WM_NAME`, `WM_NAME`,
   `WM_WINDOW_ROLE`, unescaping quoted strings with `json.loads` fallback; caps title/role.
4. `active_window()`: parses `_NET_ACTIVE_WINDOW`, treats `0x0` as no window.
5. `windows()`: enumerates `_NET_CLIENT_LIST` (≤128), skips failures, keeps entries with a class.

## Phase 2 — Rule matching and selection (implemented)

6. `match_rule()`: first match wins; class exact or dot-component; title substring; role exact.
7. `Runtime.update_follow()`: computes rule/target, builds an identity tuple, publishes only on
   change, cancels held work when the target changes.
8. `Runtime._follow_loop()`: 0.4 s wait, snapshots settings under the lock, skips when disabled,
   unavailable or config is in error, re-checks settings before applying.
9. `Runtime.save()`: clears `follow_selection`/`follow_identity` so a saved config wins until the
   next observation.

## Phase 3 — Launching (implemented)

10. `applications()`: scans XDG data dirs, parses `[Desktop Entry]`, filters type/hidden, maps field
    codes, prefixes terminal entries, dedupes by relative path, sorts, caps at 256, prefers
    `gtk-launch <id>`.
11. `focus_application()`: X11 + `wmctrl` only; matches class exactly or as a component; activates
    via `wmctrl -ia`.
12. `cli_terminal.launch()`: resolves the tool (`PATH` then three home directories), requires
    `gnome-terminal`, runs with `--role`/`--title`/`--working-directory` and a 3 s timeout.
13. `web/follow.mjs`: rule editor backed by `/api/windows` and `/api/applications`.

## Key Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 | X11-only, explicit unavailability on Wayland | A half-working focus tracker is worse than an honest "not supported" |
| 2 | Read properties, never activate (observer path) | Privacy boundary: the daemon must not be able to raise windows it merely observes |
| 3 | First-match-wins instead of a scoring model | Users can predict the outcome by ordering rules |
| 4 | In-memory selection only | Automatic switching must not rewrite the user's config |
| 5 | Cancel held keys before switching | Otherwise a held modifier from the old profile leaks into the new one |
| 6 | Parse `.desktop` without executing `Exec` | Discovery must not run arbitrary commands from untrusted files |
| 7 | `gtk-launch` when present | Desktop activation handles DBus/`DBusActivatable` correctly |
| 8 | Fixed terminal `--role` | CLI tools rewrite titles; the role survives and keeps matching stable |
| 9 | 0.4 s poll | Responsive enough for window switches, cheap for `xprop` |

## Complexity Tracking

| Item | Status | Notes |
|------|--------|-------|
| `wmctrl` activation (`focus_application` returning true) | **Partial** | Matching tested; successful activation not (needs X11 + wmctrl) |
| 256-entry discovery cap | **Untested** | No fixture with many entries |
| `gtk-launch` branch | **Untested** | Tests run without `gtk-launch` present |
| Follow loop cadence and skip conditions | **Untested** | Calls tested directly; the loop's timing is not |
| Terminal `Terminal=true` fallback | **Untested** | No `.desktop` fixture with a terminal entry |

No constitution violations. Untested items are environment- or fixture-bound and listed in
`tasks.md`.
