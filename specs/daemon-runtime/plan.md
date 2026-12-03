# Implementation Plan: Daemon Runtime & CLI

**Branch**: `main` (migrated) | **Date**: 2026-12-02 | **Spec**: `specs/daemon-runtime/spec.md`

**Input**: Existing implementation in `vibetool/runtime.py` and `vibetool/__main__.py`,
reverse-engineered.

## Summary

`Runtime` is the composition root: it owns the config store, the event bus, the input backend, the
voice stack, the action runner, gesture interpretation and the device, and runs two daemon threads
(device loop, follow loop). `__main__.py` is a thin CLI that either prints diagnostics or wires
runtime + HTTP server with signal handling.

## Technical Context

**Language/Version**: Python 3.8+

**Primary Dependencies**: stdlib only (`threading`, `copy`, `time`, `os`, `shutil`, `signal`,
`argparse`, `json`).

**Storage**: config file via `ConfigStore`; everything else in memory.

**Testing**: `tests/test_runtime_api.py::RuntimeTests` (7 cases), `APITests` end-to-end through the
HTTP layer, `tests/test_workspace.py` (dispatch-related), `tests/test_voice.py` (voice wiring).

**Constraints**: one lock (`RLock`) guarding state; device access only from the device loop; no
blocking work on the UI thread; bounded joins on shutdown.

**Scale/Scope**: `runtime.py` 353 lines, `__main__.py` 54; two threads; ~10 ms loop tick,
3 s rescan, 0.4 s follow poll, 5 s lighting confirmation.

## Constitution Check

*GATE: evaluated against v1.0.0.*

- **I. Standard Library Only** — PASS.
- **II. Layered Device Pipeline** — **This is the orchestrator layer.** It is the only module that
  imports `device`, `gestures`, `actions`, `uinput`, `voice` and `follow`; nothing imports
  `runtime` from below.
- **III. Single Config Schema** — PASS: `save()` validates before applying and rebuilds gesture
  timings from the persisted values.
- **IV. Device Compatibility Evidence** — PASS: lighting writes are gated on a real online device
  and confirmed by read-back; key tables and Studio heartbeat remain deliberately disabled.
- **V. Tests and Package Build** — PARTIAL: save rejection, preview, cancel, momentary layers,
  macro cancellation, bus bounding and lighting gating are covered; the device loop's
  connect/disconnect cycle, lighting timeout, preview expiry timing and CLI paths are not.

## Project Structure

### Documentation (this feature)

```text
specs/daemon-runtime/
├── spec.md
├── plan.md
└── tasks.md
```

### Source Code (repository root)

```text
vibetool/
├── runtime.py   # Runtime: composition, device loop, follow loop, dispatch, status, save, close
└── __main__.py  # CLI: --version/--simulate/--config/--port/--diagnose, signals, server wiring

tests/
├── test_runtime_api.py  # RuntimeTests + APITests
└── test_workspace.py
```

## Phase 1 — Composition (implemented)

1. Constructor builds `ConfigStore`, `EventBus`, `FakeInput`/`UInput`, `TextClient`, `Voice`,
   `ActionRunner`, `Gestures` (timings from config), `Device`, status and threads.
2. `start()` starts the device and follow threads; `selection()` prefers the follow selection.

## Phase 2 — Device loop (implemented)

3. `_loop()`: 10 ms wait; handle refresh requests (cancel, close, immediate rescan); scan every 3 s
   when not simulating; connect only if nothing selected and no config error; `device.poll()`.
4. Lighting pending deadline → `timeout` status; `gestures.tick()`; preview expiry.
5. `OSError` handling: cancel, close, record status, publish only on change.
6. `voice.tick()` runs outside the lock.

## Phase 3 — Dispatch (implemented)

7. `bindings()`: overlay top layer, inherit resolution downward, edge-action collapse.
8. `raw_event()`: publish raw, map signature to control, synthesize rotation pulses.
9. `control_event()`: validate, publish, suppress on config error/preview/missing device, then
   `gestures.edge()`.
10. `dispatch()`: momentary overlay, PTT voice, layer/profile switch, held shortcut, else submit.
11. `switch()`: reset gestures, clear overlays, update follow or stored selection, publish.
12. `deliver_text()`: X11 auto-paste vs Wayland notice, simulation stub.
13. `device_status()`: battery/lighting/online, confirmation and clearing on offline.

## Phase 4 — Control surfaces (implemented)

14. `set_lighting()` with the four refusal conditions and a 5 s confirmation deadline.
15. `read_device_status()`, `preview(0–30)`, `cancel()`, `save()` (validate → persist → reset
    follow → cancel → rebuild gestures → request refresh).
16. `state()` and `capabilities()` (including honest notes about PATH checks and disabled hardware
    writes).
17. `close()`: stop event, bounded joins, cancel, close device, voice, runner, helper.

## Phase 5 — CLI (implemented)

18. `--diagnose` prints JSON (python, session, devices, uinput access, `parec`/`whisper-cli`) and
    returns before constructing `Runtime`.
19. Server startup failure closes the runtime and exits 1.
20. SIGINT/SIGTERM trigger a single shutdown in a separate thread; `serve_forever` wrapped in
    `try/finally` closing runtime and server.

## Key Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 | Single `RLock` for runtime state | Simplicity over fine-grained locking; the work under it is short |
| 2 | Device access only from the device thread | Avoids concurrent `select` on the same descriptors |
| 3 | `refresh_requested` instead of restarting the process | Config changes must reconnect without losing the HTTP server |
| 4 | Publish edges even when suppressed | The UI must still show physical activity during preview or config errors |
| 5 | Lighting confirmed by read-back | Firmware drops writes silently; a write is not a success |
| 6 | Validate before mutate on save | A rejected config must not disturb the running one |
| 7 | Bounded joins in `close()` | A wedged worker must not hang `systemctl stop` |
| 8 | `--diagnose` before runtime construction | Diagnostics must not open hidraw or `/dev/uinput` |

## Complexity Tracking

| Item | Status | Notes |
|------|--------|-------|
| Device loop connect/disconnect/reconnect cycle | **Untested** | Requires stubbing `Device`/`discover` and a fake clock |
| Lighting confirmation timeout (5 s) | **Untested** | Only the refusal conditions are asserted |
| Preview expiry timing | **Untested** | Suppression tested; automatic expiry not |
| `--diagnose` output and no-side-effect guarantee | **Untested** | Manual only |
| Signal handling and double shutdown | **Untested** | Manual only |
| `capabilities()` honesty notes | **Untested** | Values assembled from `shutil.which` and env |

No constitution violations. Principle V is PARTIAL for this feature because the loop is the least
testable part; `tasks.md` lists the stubbing work needed to close it.
