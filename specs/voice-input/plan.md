# Implementation Plan: Voice Capture & Text Delivery

**Branch**: `main` (migrated) | **Date**: 2026-12-02 | **Spec**: `specs/voice-input/spec.md`

**Input**: Existing implementation in `vibetool/voice.py`, `vibetool/transcribe_worker.py`,
`vibetool/text_helper.py` and `packaging/vibetool-voice`, reverse-engineered.

## Summary

A three-process design: the daemon records with `parec`, a short-lived Python worker performs
transcription (local command, whisper.cpp, or remote API), and a GTK3 helper owns the clipboard
and the result window. The daemon only orchestrates state, cancellation, and delivery. Audio is
always temporary and always deleted.

## Technical Context

**Language/Version**: Python 3.8+; GTK3 via `python3-gi` for the helper

**Primary Dependencies**: stdlib for capture/transcription orchestration (`subprocess`, `wave`,
`tempfile`, `threading`, `urllib`), plus system binaries `parec`, `whisper-cli` (optional) and
`python3-gi` (system package declared in the `.deb`).

**Storage**: a `TemporaryDirectory` per recording; nothing persists except the transcript handed
to the UI.

**Testing**: `tests/test_voice.py` (8 cases), runtime delivery tests in `test_runtime_api.py`.

**Constraints**: no secrets in config or logs; no redirects on authenticated requests; 1 MiB
response/output cap; cancellation must kill processes.

**Scale/Scope**: `voice.py` 181 lines, `transcribe_worker.py` 93, `text_helper.py` 145 (~80 of
which are GTK UI), ~107 lines of tests.

## Constitution Check

*GATE: evaluated against v1.0.0.*

- **I. Standard Library Only** — PASS for runtime code; GTK3 is a system package used only by the
  helper, which is the same policy as `python3-gi` in `Depends:`.
- **II. Layered Device Pipeline** — PASS: `voice.py` is a leaf; it imports only `terminate` from
  `actions.py` and is called by `runtime.py`. It never touches `device.py`.
- **III. Single Config Schema** — PASS: voice settings are validated in `config.py` (including the
  env-var-only credential rule) and mirrored in the UI.
- **IV. Device Compatibility Evidence** — N/A (audio path, not the HID protocol).
- **V. Tests and Package Build** — PARTIAL: state machine, cleanup on failure/cancel, missing
  recorder, missing model, missing API key and multipart/unicode are covered; X11 auto-paste,
  helper socket protocol, redirect refusal and real `parec` are not.

## Project Structure

### Documentation (this feature)

```text
specs/voice-input/
├── spec.md
├── plan.md
└── tasks.md
```

### Source Code (repository root)

```text
vibetool/
├── voice.py              # state machine, parec capture, worker supervision, delivery
├── transcribe_worker.py  # command / whisper / api backends, redirect-safe HTTP
└── text_helper.py        # GTK3 clipboard owner + result window over a UNIX socket

packaging/
├── vibetool-voice         # status/start/stop/settings/offline/api wrapper for fcitx5 stack
├── vibetool-vinput*       # fcitx5-vinput helpers (optional path)
└── voice/                # systemd units for the optional fcitx5/vinput stack

docs/
└── fcitx5-vinput.md      # manual integration guide

tests/
└── test_voice.py
```

## Phase 1 — Capture (implemented)

1. `start()`: refuse if a worker is alive, cancel leftovers, deep-copy settings, create a temp
   directory and `audio.raw`, spawn `parec` with the optional `--device`, set a `max_seconds`
   deadline, state `recording`.
2. `tick()`: detect a dead recorder (error + hint) or the deadline (auto-stop).
3. `stop()`: terminate the recorder, close the file, hand the temp directory to the worker thread,
   state `transcribing`.

## Phase 2 — Transcription (implemented)

4. Worker writes a WAV header for the raw PCM (even-length frames), dumps settings to
   `backend.json`, and runs `python -m vibetool.transcribe_worker` with stdout redirected to
   `result.txt`.
5. Supervision loop: generation check, output-size cap (1 MiB), timeout, non-zero exit → generic
   error, empty result → error.
6. `transcribe()`: `command` (placeholder substitution, missing `{audio}` appends the path),
   `whisper` (`-otxt`, model existence check), `api` (HTTPS/loopback guard, URL credential guard,
   env token, multipart with `response_format=json`, `NoRedirect` opener, 1 MiB cap).
7. `finally`: terminate the process and clean the temporary directory.

## Phase 3 — Delivery (implemented)

8. `confirm()`: only in `ready`, call `deliver(text)`, state `delivered`; failure → error with a
   "copy from the web interface" hint.
9. `runtime.deliver_text()`: on X11 send the text with `show=False` then `CTRL+V` after 0.1 s;
   elsewhere send with `show=True` and publish a manual-paste notice; simulation publishes
   `simulated_action`.
10. `TextClient`: connect to `$XDG_RUNTIME_DIR/vibetool/text.sock`, start the helper on first use,
    retry 30×0.1 s, require `OK`, kill the helper on `close()`.
11. Helper: `flock` on `text.sock.lock`, `0600` socket, GTK3 clipboard owner and result window.
12. `cancel()`: generation bump, cleanup recording, terminate process, clear result, state `idle`.

## Key Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 | Transcribe in a subprocess, not a thread | A wedged model or HTTP request must be killable |
| 2 | Generation counter instead of locks around the result | Late results from a cancelled run are dropped without races |
| 3 | Temp directory per recording | Guarantees audio is removed even on crash paths |
| 4 | Three backends | Local printer-command, whisper.cpp offline, or remote API — different privacy/cost tradeoffs |
| 5 | Env-var token, `NoRedirect` opener | Prevents token leakage through logs, exports and redirects |
| 6 | Separate GTK3 helper process | GTK must not be imported into the daemon; the helper can also own the result window |
| 7 | Clipboard + manual paste on Wayland | No portable injection primitive; pretending otherwise breaks on niri/GNOME |
| 8 | Hold `RIGHTALT` preset for fcitx5-vinput | Reuses an external, maintained ASR stack when the user prefers it |

## Complexity Tracking

| Item | Status | Notes |
|------|--------|-------|
| X11 auto-paste (`CTRL+V` after copy) | **Untested** | `deliver_text` branch not asserted |
| `TextClient`/GTK helper protocol | **Untested** | Requires a display; no socket-level test |
| Redirect refusal (`NoRedirect`) | **Untested** | Code inspection only |
| Real `parec` capture | **Untested** | Recorder mocked in tests |
| `whisper` success path | **Untested** | Only the missing-model failure is covered |
| `auto_insert` | **Untested** | Flag plumbed but not exercised |

No constitution violations. Untested areas are environment-bound (display, audio, network) and are
listed in `tasks.md` with the cheapest achievable substitutes.
