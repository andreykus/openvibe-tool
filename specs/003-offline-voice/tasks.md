# Tasks: Offline Voice Pipeline

**Feature**: `specs/003-offline-voice/` | **Status**: implemented (retro-spec)

- [X] T001 Mediator `vibetool/voice_backends.py` with `select`, `describe` and per-backend network classification
- [X] T002 Whisper and sherpa adapters with availability checks and argv construction
- [X] T003 API adapter: HTTPS/loopback guard, no redirects, 1 MiB cap
- [X] T004 Recorder selection (`parec` -> `pw-record`) and capability reporting
- [X] T005 `scripts/vosk-transcribe.py` (WAV reader, no ffmpeg) and README setup section
- [X] T006 Default mapping and migration for `keyboard:08:0b -> top`
- [X] T007 Tests: mediator, network classification, recorder, packaging rule
- [X] T008 Microphone indicator in the header (idle/recording/transcribing/ready/error, pulse on record)
- [X] T009 Delivery tests: X11 copy+Ctrl+V, Wayland copy+notice, simulation inert
- [X] T010 Browser test: indicator leaves idle on recording and returns on cancel
