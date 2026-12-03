# Feature Specification: Voice Capture & Text Delivery

**Feature Branch**: `main` (pre-existing feature, migrated)

**Created**: 2026-12-02

**Status**: migrated

**Input**: Reverse-engineered from `vibetool/voice.py`, `vibetool/transcribe_worker.py`,
`vibetool/text_helper.py`, `packaging/vibetool-voice`, `docs/fcitx5-vinput.md` and
`tests/test_voice.py`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Hold the voice key and get text (Priority: P1)

A user holds the top key, speaks, releases; the daemon stops recording, transcribes in the
background, and delivers the text.

**Why this priority**: voice input is the device's headline feature.

**Independent Test**: `VoiceTests` with a fake recorder and command backend.

**Acceptance Scenarios**:

1. **Given** idle state, **When** recording starts, **Then** `parec --format=s16le --rate=16000
   --channels=1` runs into a private temporary file and state becomes `recording`.
2. **Given** a recording in progress, **When** the key is released, **Then** the recorder is
   terminated, the raw audio is wrapped into a 16 kHz mono WAV, a transcription subprocess starts,
   and state becomes `transcribing`.
3. **Given** a transcription result, **When** it completes, **Then** state becomes `ready` and the
   text is available to the UI; with `auto_insert` it is delivered immediately.
4. **Given** a recording shorter than 3200 bytes (0.1 s), **When** transcription runs, **Then** it
   fails with "Recording is too short" instead of sending silence upstream.

### User Story 2 - Cancellation is immediate and complete (Priority: P1)

Pressing cancel (or a disconnect) stops recording, kills the worker, deletes the audio, and
returns to idle.

**Why this priority**: a stuck transcription process holds the microphone and leaks audio.

**Independent Test**: `test_cancellation_kills_worker_and_deletes_audio`,
`test_failed_backend_removes_audio`.

**Acceptance Scenarios**:

1. **Given** a running transcription, **When** cancelled, **Then** the generation counter
   advances, the process is terminated, and the temporary directory is removed.
2. **Given** a failed backend, **When** the worker exits, **Then** audio is deleted and the error
   is generic ("check backend executable, model, network and credentials") without response
   bodies or tokens.
3. **Given** a recording that exceeds `max_seconds`, **When** the tick observes the deadline,
   **Then** it stops automatically.
4. **Given** a recorder that dies mid-recording, **When** polled, **Then** state becomes `error`
   with a microphone hint.

### User Story 3 - Three transcription backends (Priority: P1)

Local command, local whisper.cpp, or a remote OpenAI-compatible endpoint.

**Why this priority**: hardware and privacy constraints differ per user; one backend cannot fit.

**Independent Test**: worker unit tests for command, whisper (missing model), API (missing key,
multipart, unicode).

**Acceptance Scenarios**:

1. **Given** `backend=command`, **When** transcribing, **Then** `{audio}`/`{language}` placeholders
   are substituted, a missing `{audio}` appends the path, non-zero exit fails, and stdout becomes
   the result.
2. **Given** `backend=whisper`, **When** the model file is missing, **Then** the worker fails
   before spawning anything; otherwise `whisper-cli -m <model> -f <audio> -otxt -of <out> -nt -np`
   runs and the `.txt` is read.
3. **Given** `backend=api`, **When** the key env var is empty, **Then** it fails; otherwise a
   multipart request is sent with `Authorization: Bearer <env value>` and the response `text` is
   returned.

### User Story 4 - Remote calls cannot leak credentials (Priority: P1)

HTTPS only (or loopback HTTP), no credentials in the URL, no redirects followed, bounded response.

**Why this priority**: the API key is the only secret the daemon holds.

**Independent Test**: `test_api_missing_secret`, `test_api_multipart_and_unicode`, config
validation for URLs.

**Acceptance Scenarios**:

1. **Given** a non-HTTPS non-loopback URL, **When** transcribing, **Then** the worker refuses.
2. **Given** a URL with userinfo, **When** transcribing, **Then** the worker refuses.
3. **Given** an HTTP 3xx response, **When** received, **Then** the redirect is not followed (the
   `Authorization` header is never forwarded).
4. **Given** a response larger than 1 MiB, **When** read, **Then** it fails instead of exhausting
   memory.

### User Story 5 - Text lands at the cursor (Priority: P2)

Delivered text goes to the clipboard through a GTK3 helper; on X11 it is pasted automatically, on
Wayland the user pastes manually.

**Why this priority**: delivery is what makes transcription useful, but it depends on the session.

**Independent Test**: `deliver_text` behavior in runtime tests; helper protocol exercised
indirectly.

**Acceptance Scenarios**:

1. **Given** X11 with insert enabled, **When** text is delivered, **Then** the helper copies it and
   `CTRL+V` is sent after 0.1 s (cancellable).
2. **Given** Wayland, **When** text is delivered, **Then** the helper copies it and a notice says
   text is on the clipboard for manual paste.
3. **Given** no helper yet, **When** the client connects, **Then** it starts
   `python3 -m vibetool.text_helper`, retries up to 30×0.1 s, and fails with a clear message if the
   helper dies.
4. **Given** a simulated daemon, **When** text is delivered, **Then** only a
   `simulated_action` event is published.

### User Story 6 - Alternative path: fcitx5-vinput (Priority: P3)

Users who prefer fcitx5 trigger a held `RIGHTALT` and let `fcitx5-vinput` do recognition; the
repository ships helper wrappers instead of duplicating that stack.

**Why this priority**: optional integration, documented rather than implemented in-process.

**Independent Test**: documentation review plus the preset that binds held `RIGHTALT`.

**Acceptance Scenarios**:

1. **Given** the Codex/Claude presets, **When** the top key is pressed, **Then** `RIGHTALT` is held
   for the duration of the press (compatible with `fcitx5-vinput` hold mode).
2. **Given** `vibetool-voice` wrappers, **When** the user runs `status`, **Then** no credentials are
   printed.

### Edge Cases

- Temporary directories are private (`TemporaryDirectory(prefix="vibetool-audio-")`) and removed on
  every path, including cancellation and failure.
- Output files are polled during transcription and capped at 1 MiB.
- A second `start()` while a worker is alive is ignored (the previous audio must be deleted first).
- `TextClient.send` uses a 5 s socket timeout and requires an `OK` reply.
- The helper socket lives in `$XDG_RUNTIME_DIR/vibetool/text.sock` with mode `0600`; an existing
  socket owned by another user aborts startup (`PermissionError`).
- `uiovoice.confirm` outside `ready` state is a no-op.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Recording MUST use `parec` at 16 kHz mono s16le into a private temp file, honouring a
  configured source device.
- **FR-002**: States MUST follow `idle → recording → transcribing → ready → delivered`, with
  `error` on any failure and `idle` after cancel.
- **FR-003**: Recording MUST stop automatically at `max_seconds` and when the recorder dies.
- **FR-004**: Transcription MUST run in a separate process (`python -m vibetool.transcribe_worker`)
  so a hung backend can be killed.
- **FR-005**: The worker MUST support `command`, `whisper` and `api` backends with the documented
  argument construction.
- **FR-006**: Audio shorter than 3200 bytes MUST be rejected before transcription.
- **FR-007**: Transcription MUST honour `timeout_seconds` and MUST fail on non-zero exit.
- **FR-008**: Remote transcription MUST require HTTPS (or loopback HTTP), MUST refuse URL
  credentials, MUST read the token from the configured environment variable, MUST NOT follow
  redirects, and MUST cap the response at 1 MiB.
- **FR-009**: Result text MUST be non-empty, trimmed and UTF-8.
- **FR-010**: Cancellation MUST advance a generation counter, terminate processes, delete audio and
  suppress late results.
- **FR-011**: Errors surfaced to the UI MUST be generic; no response bodies, tokens or file paths.
- **FR-012**: `auto_insert` MUST deliver text automatically when the result is ready.
- **FR-013**: Text delivery MUST go through the GTK3 helper over a Unix socket in the runtime
  directory, started on demand, retried, and killed on shutdown.
- **FR-014**: Delivery MUST paste automatically only on X11; elsewhere it MUST publish a
  manual-paste notice.
- **FR-015**: Simulation MUST NOT access the microphone or run transcription; delivery becomes a
  simulated event.

### Key Entities

- **Voice state**: `state`, `result`, `error` (exposed in `/api/state`).
- **Backend settings**: `backend`, `source`, `max_seconds`, `timeout_seconds`, `auto_insert`,
  `command[]`, `whisper_executable`, `model_path`, `language`, `api_url`, `api_model`,
  `api_key_env`.
- **Helper protocol**: one JSON line `{text, show}` → reply `OK`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A recording produces a valid 16 kHz mono WAV and the configured backend receives it
  (tested for `command`).
- **SC-002**: Cancellation during recording or transcription leaves no temp directory and no child
  process (tested).
- **SC-003**: A failing backend leaves no audio and reports a generic error (tested).
- **SC-004**: A missing model file, missing API key or invalid URL fails before any network or
  process work (tested).
- **SC-005**: A 3xx response never forwards the bearer token (code-level guarantee; see gaps).
- **SC-006**: Responses and outputs over 1 MiB are rejected, not buffered.
- **SC-007**: Delivery on Wayland publishes exactly one manual-paste notice; on X11 it sends one
  `CTRL+V`.
- **SC-008**: Simulation performs no microphone access and no subprocess spawn.

## Assumptions

- `parec` (PulseAudio/PipeWire) exists; the UI reports `parec` availability in capabilities.
- `whisper-cli` (whisper.cpp) or a remote endpoint is installed by the user; nothing is bundled.
- On Wayland no portable text injection exists, so clipboard + manual paste is the honest limit.
- The GTK3 helper requires `python3-gi` and a running desktop session.
- `fcitx5-vinput` integration is optional and documented, not implemented here.
- Microphone choice is the user's configured source; the AU05 has its own USB capture card.
