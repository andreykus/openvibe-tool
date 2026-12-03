# Feature Specification: Offline Voice Pipeline

**Feature Branch**: `main` (implemented; retro-spec)

**Created**: 2026-12-02

**Status**: implemented

**Input**: Reverse-engineered from the code delivered earlier: `vibetool/voice_backends.py`,
`vibetool/voice.py` (recorder selection), `scripts/vosk-transcribe.py`, `vibetool/config.py`
(voice settings and key mapping migration), plus the runtime diagnostics.

## Why this exists

Voice was documented as "offline by default", but the implementation only knew `parec`, shipped
Chinese-oriented advice, and had no way to say "this backend needs the network". The result was a
half-transparent feature: users could not tell whether their audio leaves the machine, and on
PipeWire-only systems recording silently failed.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See and choose where speech is recognized (Priority: P1)

The user opens the voice settings, sees the available backends and whether the selected one uses the
network, and picks an offline one.

**Independent Test**: `/api/capabilities` lists `command`, `whisper`, `sherpa`, `api` with network
flags; `voice_network` follows the selected backend.

**Acceptance Scenarios**:

1. **Given** backend `whisper`, `sherpa` or `command`, **When** capabilities are read, **Then**
   `voice_network` is `false`.
2. **Given** backend `api` with an external URL, **When** capabilities are read, **Then**
   `voice_network` is `true`.
3. **Given** backend `api` pointing at `127.0.0.1`/`localhost`/`::1`, **When** capabilities are read,
   **Then** it counts as local (`false`).

### User Story 2 - Local engines are first-class adapters (Priority: P1)

`whisper` and `sherpa` are selected by id; the mediator validates what each needs before running.

**Independent Test**: mediator tests for availability and argv construction.

**Acceptance Scenarios**:

1. **Given** `whisper` without a model file, **When** transcription starts, **Then** it fails with a
   model message instead of spawning a process.
2. **Given** `sherpa` with a model directory containing `tokens.txt` plus `model.onnx` (paraformer)
   or `encoder/decoder/joiner` (transducer), **When** transcription runs, **Then** the right CLI
   arguments are produced.
3. **Given** `sherpa` with an unsupported layout, **When** checked, **Then** the reason names the
   missing piece.
4. **Given** any backend, **When** it is unknown, **Then** selection fails fast.

### User Story 3 - Recording works on PipeWire-only systems (Priority: P1)

If `parec` is absent, the daemon records with `pw-record` instead.

**Independent Test**: `recorder_argv` tests and a live recording on a machine without
`pulseaudio-utils`.

**Acceptance Scenarios**:

1. **Given** `parec` on PATH, **When** recording starts, **Then** the PulseAudio command line is
   used (including `--device` when a source is set).
2. **Given** only `pw-record`, **When** recording starts, **Then** a 16 kHz mono s16 stream is
   captured (`--target` for a chosen source).
3. **Given** neither tool, **When** recording starts, **Then** the UI shows a clear error.
4. **Given** a recording, **When** it is cancelled, **Then** the recorder process is terminated.

### User Story 4 - A ready offline Russian setup (Priority: P2)

The repository ships a Vosk path that needs no ffmpeg and no network after the model download.

**Independent Test**: `scripts/vosk-transcribe.py` on a silent WAV exits 0; live dictation returns
text.

**Acceptance Scenarios**:

1. **Given** the Vosk model and the helper, **When** the helper runs on 16 kHz mono WAV, **Then** it
   prints the recognized text.
2. **Given** the helper installed as the `command` backend, **When** the user holds the voice key
   and speaks, **Then** the text appears in `voice.text`.
3. **Given** no ffmpeg installed, **When** the helper runs, **Then** it still works (WAV is read
   directly).

### User Story 5 - The voice key is recognized on every firmware (Priority: P1)

Some units send the voice key as `Meta+H` (`keyboard:08:0b`) instead of a dedicated scancode; the
default mapping and config migration cover both.

**Independent Test**: mapping unit test and a live press producing `control: top`.

**Acceptance Scenarios**:

1. **Given** a default configuration, **When** it is created, **Then** both `keyboard:00:01` and
   `keyboard:08:0b` map to `top`.
2. **Given** an existing configuration without the Meta+H entry, **When** it is migrated, **Then**
   the entry is added and the user's own mappings are preserved.
3. **Given** the device, **When** the voice key is pressed, **Then** the daemon reports
   `control: top` and push-to-talk starts.

### Edge Cases

- `sherpa` model layouts vary; unsupported ones fail with a message, never a crash.
- A remote API redirect must not forward the authorization header.
- A recording shorter than 0.1 s is rejected before transcription.
- Meta+H from a real keyboard is irrelevant: the AU05 interface is grabbed exclusively.

## Requirements *(mandatory)*

- **FR-001**: A mediator MUST select the backend by `voice.backend` and expose per-backend network
  classification.
- **FR-002**: `whisper` MUST require an existing model file; `sherpa` MUST validate the model layout;
  `command` MUST require a configured command; `api` MUST require the credential env var.
- **FR-003**: `api` MUST use HTTPS or loopback HTTP, MUST refuse URL credentials, MUST not follow
  redirects, and MUST cap the response at 1 MiB.
- **FR-004**: Recording MUST prefer `parec` and fall back to `pw-record`; both MUST capture 16 kHz
  mono s16 into the private temporary file.
- **FR-005**: The chosen recorder and the backend list MUST be exposed in `/api/capabilities`.
- **FR-006**: A Vosk helper MUST transcribe a 16 kHz mono WAV without ffmpeg.
- **FR-007**: The default device mapping MUST include `keyboard:08:0b → top`; migration MUST add
  missing default mappings without overwriting user entries.
- **FR-008**: Cancellation MUST terminate the recorder and the transcription process and delete
  audio.
- **FR-009**: The interface MUST show a microphone indicator that follows the voice state
  (`idle`, `recording`, `transcribing`, `ready`, `error`) and announces it to assistive technology.
- **FR-010**: Delivery MUST copy the text through the helper and, on X11, send `CTRL+V`; on Wayland
  it MUST copy and notify instead; simulation MUST not touch the helper.
- **FR-011**: Push-to-talk MUST be global: it MUST start regardless of which window is focused.
  Window focus reports are informational only, exposed in `/api/state` for the desktop shell and
  the OpenCode pill, and MUST NOT block recording. A focused report older than 20 s counts as
  closed for status purposes only.
- **FR-012**: When `voice.source` is empty, the recorder MUST prefer the PipeWire `Audio/Source`
  whose name or description contains `AU05` (read through `pw-dump`), falling back to the system
  default; an explicitly configured source always wins. This keeps the deck microphone in use when
  the desktop default is the built-in one.
- **FR-013**: The mediator MUST offer a first-class `vosk` backend with `voice.vosk_python` and
  `voice.vosk_model`. Empty values MUST auto-discover the standard venv, the `uv` tool venv, and
  the model under `~/.local/share/vibetool/models`; the privileged daemon MUST NOT import `vosk`.
- **FR-014**: The package MUST ship no recognition models. Instead it MUST expose a catalogue of
  available models (engine, language, size, fixed HTTPS URL) and download exactly the selected
  entry under `$XDG_DATA_HOME/vibetool/models`; user-supplied download URLs MUST be rejected.
- **FR-015**: `POST /api/voice/install` MUST start one background installation, publish
  `voice_install` progress events, and on success write the backend and its paths into the saved
  configuration. A second concurrent installation MUST be refused.
- **FR-016**: The voice settings MUST show the catalogue with installed state, size, and
  “Download”/“Use” actions, and MUST include `vosk` in the backend list. An installation error
  MUST leave the active configuration unchanged and show an actionable message.

## Success Criteria *(mandatory)*

- **SC-001**: `voice_network` is `false` for `whisper`/`sherpa`/`command` and for loopback `api`.
- **SC-002**: Mediator tests cover availability, unknown backend, sherpa layouts and argv.
- **SC-003**: Recorder selection tests cover `parec`, `pw-record`, source handling and the
  no-recorder error.
- **SC-004**: Live dictation with Vosk returns recognized Russian text.
- **SC-005**: A live press of the voice key yields `control: top` on the Meta+H firmware.
- **SC-006**: Existing tests pass; no new runtime dependency is added.

## Verification Record

### 2026-12-03 — first-class engines and on-demand models

- `voice.backend = vosk` uses `voice.vosk_python`/`voice.vosk_model`, auto-discovers the `uv` venv
  and the model under `~/.local/share/vibetool/models`, and never imports `vosk` in the daemon.
- The model catalogue lists Vosk small/large (ru) and small (en), plus Sherpa small/full (ru).
  `POST /api/voice/install` downloads one entry in the background, publishes `voice_install`
  progress, and writes the engine paths into the saved configuration.
- Live check: Vosk small-ru was already present; Sherpa small-ru was downloaded through the API
  (binary + model), verified on its bundled Russian test WAV, and transcribed
  «родион потапыч высчитывал каждый новый вершок углубления и давно определил про себя».
- The UI lists all five entries with size and installed state and offers Download/Use; a headless
  browser check found the expected rows and `backend = vosk`.

### 2026-12-03 — live microphone and dictation

- Pressing the top key produces `keyboard:08:0b` → `control top` press, and release ends the
  action (`GESTURE top press voice` / `top release voice` in `/api/events`).
- Recording uses `pw-record` (16 kHz mono s16); transcription uses Vosk
  `vosk-model-small-ru-0.22` through `scripts/vosk-transcribe.py`. No network STT is involved.
- A live utterance was transcribed to Russian text and delivered to the focused composer
  (OpenCode pill: `POST /api/voice/claim` + `screen.composer.insert`). The user confirmed the
  microphone works.

## Assumptions

- Vosk model and the `vosk` CLI are installed by the user (88 MB), not bundled in the `.deb`.
- `pw-record` and `parec` produce the same PCM layout for the WAV wrapper.
- Meta+H is a firmware-level shortcut, not a user remap; the AU05 is grabbed exclusively so no real
  keyboard chord leaks in.
