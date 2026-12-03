# Tasks: Voice Capture & Text Delivery

**Feature**: `specs/voice-input/` | **Status**: migrated — `[x]` means "present in code".

## Path Conventions

- Source: `vibetool/voice.py`, `vibetool/transcribe_worker.py`, `vibetool/text_helper.py`,
  `packaging/vibetool-voice`, `packaging/vibetool-vinput*`
- Tests: `tests/test_voice.py`, `tests/test_runtime_api.py`

## Phase 1: Capture

- [x] T001 Implement `Voice` state machine (`idle/recording/transcribing/ready/delivered/error`)
- [x] T002 Spawn `parec` (s16le, 16 kHz, mono) into a private temporary raw file, honouring `source`
- [x] T003 Enforce `max_seconds` in `tick()` and detect a dead recorder
- [x] T004 Refuse `start()` while a worker thread is alive
- [x] T005 Clean up recorder, file and temp directory on every failure path

## Phase 2: Transcription

- [x] T006 Wrap raw PCM into a 16 kHz mono WAV (even frame count) in the temp directory
- [x] T007 Spawn `python -m vibetool.transcribe_worker` with stdout redirected to `result.txt`
- [x] T008 Reject recordings shorter than 3200 bytes
- [x] T009 Enforce `timeout_seconds`, output cap (1 MiB) and non-zero exit handling
- [x] T010 Implement the `command` backend with `{audio}`/`{language}` substitution and stdout capture
- [x] T011 Implement the `whisper` backend (`whisper-cli -otxt`) with model existence check
- [x] T012 Implement the `api` backend: HTTPS/loopback guard, URL credential guard, env token, multipart, `NoRedirect`, 1 MiB cap
- [x] T013 Use a generation counter so cancelled results are dropped
- [x] T014 Terminate the worker and delete audio in `finally`
- [x] T015 Report generic errors without tokens, response bodies or paths

## Phase 3: Delivery

- [x] T016 Implement `confirm()` restricted to `ready`, delivering text once
- [x] T017 Implement `auto_insert` delivery on ready
- [x] T018 Implement `TextClient` over `$XDG_RUNTIME_DIR/vibetool/text.sock` with lazy helper start and retries
- [x] T019 Implement the GTK3 helper: `flock` lock, `0600` socket, clipboard owner, result window
- [x] T020 Implement X11 auto-paste (`CTRL+V`) and the Wayland manual-paste notice
- [x] T021 Publish `simulated_action` instead of touching audio in simulation
- [x] T022 Implement `cancel()` (generation bump, cleanup, terminate, idle) and `close()` with join
- [x] T023 Ship `vibetool-voice` and `vibetool-vinput*` wrappers for the optional fcitx5 path

## Phase 4: Tests

- [x] T024 [P] External command backend: WAV creation, stdout result, cleanup
- [x] T025 [P] Failed backend removes audio
- [x] T026 [P] Cancellation kills the worker and deletes audio
- [x] T027 [P] Timeout path
- [x] T028 [P] Missing recorder is visible as an error
- [x] T029 [P] Whisper with a missing model fails fast
- [x] T030 [P] API without a secret fails fast
- [x] T031 [P] API multipart body with unicode text

## Gaps (not covered — tracked for follow-up)

- [ ] T032 [US5] Test the X11 delivery branch (`CTRL+V` after copy, cancellable delay)
- [ ] T033 [US5] Test `TextClient` protocol against a stub UNIX-socket server (`OK` and refusal)
- [ ] T034 [US4] Test that a 3xx response is not followed and the Authorization header is not forwarded
- [ ] T035 [US1] Test real `parec` capture with a null source (`-n` / `parec --raw`) in CI
- [ ] T036 [US3] Test the whisper success path with a fake `whisper-cli` script that writes `.txt`
- [ ] T037 [US1] Test `auto_insert` triggers delivery exactly once

## Dependencies & Execution Order

T033 and T036 are self-contained and can run in CI without a display or model. T032/T035 require a
session and audio device and may stay manual, documented as such.

## Notes

- Nothing here was written by the migration.
- Untested branches are environment-bound; the spec records them as assumptions where CI cannot
  reach them.
