# Implementation Plan: AU05 Protocol & Device Pipeline

**Branch**: `main` (migrated, no feature branch) | **Date**: 2026-12-02 | **Spec**: `specs/au05-protocol/spec.md`

**Input**: Existing implementation in `vibetool/protocol.py`, `vibetool/device.py`,
`vibetool/events.py`, `vibetool/gestures.py`; reverse-engineered, not designed up front.

## Summary

A stdlib-only pipeline that turns AU05 hardware reports into deterministic control edges:
sysfs discovery → hidraw/evdev acquisition → report decoding (standard HID and encrypted
vendor channel) → gesture interpretation → callback into the runtime. Two observation channels
exist (standard HID reports on interface `02`, vendor frames on `03`), one shared event fan-out,
and one pacing layer for writes back to the device.

## Technical Context

**Language/Version**: Python 3.8+ (verified on 3.12; CI matrix 20.04/22.04/24.04)

**Primary Dependencies**: standard library only — `struct`, `os`, `fcntl`, `select`, `time`,
`queue`, `threading`, `copy`. No third-party packages, per constitution Principle I.

**Storage**: none for this feature; device state is in-memory. Configuration lives in
`vibetool/config.py` (separate feature) and is only read by `Device.connect(settings)`.

**Testing**: `unittest` (`tests/test_core.py`: `ProtocolTests`, `GestureTests`, `DeviceTests`),
fixtures in `tests/fixtures/au05-standard-session.json`; descriptor-level behavior mocked with
`unittest.mock.patch` on `vibetool.device.os.open`, `fcntl.ioctl`, `os.close`.

**Target Platform**: Linux (hidraw + evdev + sysfs). No Windows/macOS path in this feature.

**Project Type**: single package (`vibetool/`) with a static web UI in `web/` that consumes the
events produced here — not part of this feature's code.

**Performance Goals**: input latency budget dominated by polling; writes paced at 0.12 s;
status refresh at 20 s; gesture windows 250 ms / 500 ms.

**Constraints**: no root at runtime; descriptors opened `O_NONBLOCK | O_CLOEXEC`; unknown
reports ignored; invalid vendor payloads return `None`, never raise.

**Scale/Scope**: one device per daemon, four logical controls (top, middle, bottom, knob) plus
two rotation directions, 399 source lines, 314 lines of tests.

## Constitution Check

*GATE: evaluated against v1.0.0.*

- **I. Standard Library Only** — PASS: `import struct`, `os`, `fcntl`, `select`, `time`,
  `queue`, `threading`, `copy` only.
- **II. Layered Device Pipeline** — PASS: `protocol` imports nothing internal; `device`
  imports `protocol`; `events` and `gestures` import stdlib only; no upward imports; runtime
  (separate module) is the only orchestrator.
- **III. Single Config Schema** — N/A for this feature, except that `Device.connect()` accepts
  the `serial`/`usb_path`/`input_mode` settings owned by `config.py`.
- **IV. Device Compatibility Evidence** — PASS with a caveat: the TEA key, interface numbers
  and truncation rule are inherited facts from upstream references in `THIRD_PARTY.md`; no new
  speculative packet format is introduced here.
- **V. Tests and Package Build** — PARTIAL: decoder, gestures and connect/rollback are covered;
  `poll()` pacing, disconnect handling and `EventBus` overflow are not (see Complexity
  Tracking).

## Project Structure

### Documentation (this feature)

```text
specs/au05-protocol/
├── spec.md              # this feature's behavior and acceptance criteria
├── plan.md              # this file
└── tasks.md             # completed work + identified gaps
```

### Source Code (repository root)

```text
vibetool/
├── protocol.py   # report formats: TEA vendor framing, standard HID decoding, status commands
├── device.py     # sysfs discovery, descriptor acquisition/rollback, poll loop, paced writes
├── events.py     # bounded fan-out bus for the web UI
└── gestures.py   # single/double/hold/pulse interpretation, edge actions, reset semantics

tests/
├── test_core.py                        # ProtocolTests, GestureTests, DeviceTests
└── fixtures/au05-standard-session.json  # recorded physical session, mapping + expected counts
```

## Phase 1 — Decoding (implemented)

1. TEA block encrypt/decrypt with 32 rounds and the upstream key; `encode_vendor` pads to 64
   bytes and prefixes `0x55`; `decode_vendor` refuses non-64/non-`0x55` frames and stops at the
   truncated final block.
2. `vendor_event` classifies plain payloads into control / battery / lighting / online and
   returns `None` otherwise, with range validation instead of exceptions.
3. `StandardDecoder` maps keyboard (id 3), consumer (id 1) and mouse/wheel (id 2) reports to
   signatures, deduplicating modifier churn by comparing the non-modifier key set.

## Phase 2 — Device I/O (implemented)

4. `discover()` walks `/sys/class/hidraw`, resolves each node to its USB parent, filters by
   VID/PID, records interface numbers, and attaches `/sys/class/input/event*` siblings.
5. `Device.connect()` filters by serial/USB path, rejects zero or multiple candidates, opens
   `02` RO and `03` RDWR non-blocking, grabs evdev siblings, and rolls back on any failure.
6. `Device.poll()` drains descriptors, dispatches standard or vendor events by `input_mode`,
   paces writes to the `03` descriptor, refreshes status every 20 s, and raises
   `Device disconnected` on a zero-length read.
7. `Device.close()` releases grabs, closes descriptors, clears queue and decoder state.

## Phase 3 — Gestures and fan-out (implemented)

8. `Gestures.edge()` snapshots bindings on press, decides immediate vs deferred resolution by
   the presence of double/hold bindings, and detects edge actions (momentary layer, PTT voice,
   hold shortcut).
9. `Gestures.tick()` fires hold at 500 ms, resolves pending clicks at 250 ms, and cancels a
   pending click when a hold consumes it.
10. `EventBus` fan-out with per-subscriber queue of 128 and drop-oldest policy.

## Key Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 | Duplicate detection by non-modifier key set, not by full report | Firmware emits modifier-only setup/teardown for one press; naive diffing produces a second unmodified action |
| 2 | Signatures are strings, not enums | They appear in logs, fixtures and tests; no serialization needed |
| 3 | Vendor decryption stops at byte 57 | The last block is truncated by the transport and cannot be decrypted |
| 4 | Invalid payloads return `None` | A malformed frame must not kill the input loop (Principle IV) |
| 5 | Exclusive evdev grab is mandatory | Without it the AU05's keyboard interface leaks ghost keypresses to the session |
| 6 | Full rollback on connect failure | A half-grabbed device blocks the keyboard until logout |
| 7 | Separate read-only `02` / read-write `03` | Writes belong on the vendor interface; the standard interface only reports |
| 8 | Write pacing at 0.12 s, queue cap 24 | Firmware drops or trips on bursts; a cap turns backpressure into a clear error |
| 9 | Poll with `select` and `O_NONBLOCK` | Single-threaded loop, no per-device threads, no blocking reads on hot-unplug |

## Complexity Tracking

| Item | Status | Notes |
|------|--------|-------|
| `Device.poll()` select loop, pacing, status refresh | **Untested** | Requires descriptor mocks or a loopback; currently only `connect()`/`discover()` are covered |
| `EventBus` drop-oldest behavior | **Untested** | Used as a collaborator in other tests, never asserted directly |
| Vendor-mode dispatch (`input_mode == "vendor"`) | **Untested** | `vendor_event` is covered; the dispatch filter in `poll()` is not |
| Keepalive claim (no 4 s disconnect) | **Not testable in CI** | Hardware-dependent; recorded as an assumption in the spec |
| X11/evdev variants | Out of scope | This feature grabs input; interpretation of window focus belongs to `follow.py` |

No constitution violations requiring justification. The untested areas are recorded as gaps in
`tasks.md` so follow-up work is tracked rather than implied.
