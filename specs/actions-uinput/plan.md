# Implementation Plan: Actions & Virtual Input

**Branch**: `main` (migrated) | **Date**: 2026-12-02 | **Spec**: `specs/actions-uinput/spec.md`

**Input**: Existing implementation in `vibetool/actions.py` and `vibetool/uinput.py`,
reverse-engineered from code and tests.

## Summary

Two cooperating pieces: a virtual input backend that writes Linux `input_event` records to
`/dev/uinput`, and an action runner that executes user-configured actions on a single worker
thread. The backend guarantees key ownership (shortcuts can share modifiers) and the runner
guarantees the input loop never blocks, with cancellation as the only way to interrupt work.
`FakeInput` mirrors the backend interface for `--simulate`.

## Technical Context

**Language/Version**: Python 3.8+ (CI: 20.04/22.04/24.04)

**Primary Dependencies**: stdlib only — `os`, `fcntl`, `struct`, `subprocess`, `signal`,
`threading`, `queue`, `time`. `/dev/uinput` ABI constants are hard-coded (`UI_SET_EVBIT`,
`UI_SET_KEYBIT`, `UI_DEV_CREATE`, `UI_DEV_DESTROY`, legacy `uinput_user_dev`).

**Storage**: none.

**Testing**: `unittest`; real `UInput` objects exercise ownership bookkeeping without writing to
the kernel descriptor; `FakeInput` used where no descriptor is needed; `_process` is mocked in
`test_website.py`.

**Target Platform**: Linux with `uinput` module; Wayland-first, X11 for window focus.

**Constraints**: no root; non-blocking, close-on-exec descriptors; no action payload in logs;
processes detached in their own session.

**Scale/Scope**: 311 source lines, 7 action kinds with side effects, one worker thread, queue of
64, ~350 lines of related tests.

## Constitution Check

*GATE: evaluated against v1.0.0.*

- **I. Standard Library Only** — PASS: stdlib imports only; `evdev`/`pynput` are deliberately not
  used (cf. the alternative Typist implementation).
- **II. Layered Device Pipeline** — PASS: `actions.py` is a leaf; its only internal import is a
  lazy `from .applications import focus_application`, so no cycle and no upward dependency.
  `uinput.py` imports nothing internal.
- **III. Single Config Schema** — N/A (entities are in-memory actions).
- **IV. Device Compatibility Evidence** — N/A (no protocol bytes), but the uinput ABI choice is a
  compatibility decision documented below.
- **V. Tests and Package Build** — PARTIAL: shortcut parsing, ownership, cancellation, repeats
  and simulate mode are covered; process lifecycle, `/dev/uinput` wiring and queue overflow are
  not (Complexity Tracking).

## Project Structure

### Documentation (this feature)

```text
specs/actions-uinput/
├── spec.md
├── plan.md
└── tasks.md
```

### Source Code (repository root)

```text
vibetool/
├── actions.py     # ActionRunner: queue, worker, dispatch, process wrapper, cancellation
├── uinput.py      # parse_shortcut, KEYS/ALIASES tables, UInput (real), FakeInput (simulate)
└── applications.py  # focus_application(), imported lazily by the runner

tests/
├── test_workspace.py      # held shortcuts, overlap ownership, repeats, cancellation, focus
├── test_website.py        # URL validation + xdg-open dispatch
├── test_runtime_api.py    # simulation never executes shell or text helper
├── test_core.py           # parse_shortcut
└── test_presets_hardware.py  # UInput instance used for lighting/scroll checks
```

## Phase 1 — Shortcut language and ABI tables (implemented)

1. `KEYS` table covers letters, digits, F1–F24, navigation, editing, numpad, media keys and mouse
   buttons; `ALIASES` normalizes `CONTROL/RETURN/WIN/ESCAPE`.
2. `parse_shortcut` validates shape (non-empty string, ≤12 keys, no duplicates, known names) and
   returns codes in input order.
3. `UInput.open()` registers EV_KEY, EV_REL, every key code, wheel axes `0/1/6/8`, writes the
   legacy `uinput_user_dev` header (needed on the 20.04 kernel) and calls `UI_DEV_CREATE`,
   then waits 0.1 s for the compositor.

## Phase 2 — Emission and ownership (implemented)

4. `_event()` writes `struct input_event` (`@llHHi`); `key()` appends a `SYN_REPORT`.
5. `shortcut()` presses in order, waits 25 ms cancellably, releases in reverse, and touches only
   codes it acquired.
6. `hold_shortcut()` maintains `hold_groups[owner]`; release computes the union of keys still
   held by other owners and skips those.
7. `scroll()` writes one relative event on axis 8, then `SYN_REPORT`.
8. `release_all()` emits releases for all held codes and clears groups; `close()` calls it, then
   `UI_DEV_DESTROY` and closes the descriptor.

## Phase 3 — Runner, policy and teardown (implemented)

9. `ActionRunner` owns a daemon worker thread, a queue of 64, an `RLock` guard, a replaceable
   cancellation event and a stopping event.
10. `submit()` never blocks: `put_nowait` and an `error` event on overflow.
11. `cancel()` swaps the event under the lock, drains the queue, then releases all keys.
12. `_execute()` dispatches by type; macros recurse with cancellable delays and per-step
    cancellation checks.
13. `_process()` spawns with `start_new_session=True`, discarded stdio, a 300 s deadline and
    `terminate()` escalation (`SIGTERM` to the process group, 1 s, then `SIGKILL`).
14. Failures publish `Action failed (<type>)` only — never payloads (constitution-adjacent
    privacy rule, also asserted by tests).
15. `close()` sets stopping, cancels, joins with 3 s timeout, closes the backend.

## Key Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 | Hand-written key table instead of `evdev`/`pynput` | Stdlib-only rule; the ABI values are stable kernel constants |
| 2 | Legacy `uinput_user_dev` header | Works on 20.04 and newer; the newer `UI_DEV_SETUP` path is unnecessary |
| 3 | Ownership map instead of a flat held set | Two bindings sharing `CTRL` must not release each other's modifier |
| 4 | Single worker thread + cancellable event | Serializes actions deterministically and keeps input latency flat |
| 5 | `SIGTERM` to the process group, then `SIGKILL` | Shell actions spawn children; group signalling avoids orphans |
| 6 | Errors report exception type only | Logs are exported in bug reports; action text may contain secrets |
| 7 | `xdg-open` for websites, `/bin/sh -c` for shell | Delegation to the desktop is the least surprising behavior |
| 8 | Focus by `wm_class` with exec fallback | Wayland exposes no portable focus control; fallback keeps the binding useful |
| 9 | 25 ms key hold | Long enough for compositor autorepeat detection, short enough to feel instant |

## Complexity Tracking

| Item | Status | Notes |
|------|--------|-------|
| `terminate()` escalation and 300 s timeout | **Untested** | `_process` is mocked everywhere; no test asserts `SIGKILL` after a `SIGTERM`-ignoring child |
| `UInput.open()` ioctl sequence / header layout | **Untested** | Tests build `UInput()` objects but never assert the `open()` syscalls |
| Queue overflow (`Action queue full`) | **Untested** | 64-element boundary not exercised |
| `close()` join timeout | **Untested** | Worker lifetime in tests is implicit |
| Real `shell`/`website` execution | **Partially tested** | Dispatch asserted with mocks; process success path not |
| `volume` mapping | **Untested** | Mapping visible in code only |

No constitution violations. Gaps are recorded in `tasks.md` (T016–T020) so Principle V stays
honestly PARTIAL for this feature until they are closed.
