# Feature Specification: OpenCode Voice-Plugin Integration

**Feature Branch**: `main` | **Created**: 2026-12-03 | **Status**: Draft

**Input**: voice for OpenCode must stay at the driver/application boundary: the deck sends a key, the
application's own voice plugin performs recognition.

## Why this exists

Recognition inside OpenCode belongs to OpenCode plugins (`@hxnnxs/opencode-voice`,
`we-the-rebel-alliance/voice-plugin`, …). Our tool is the layer between the device and the
application: it owns gestures, keyboard emulation and the on-device indicator. It must not embed a
speech engine for OpenCode.

The device already provides the microphone button (the top key) and the AU05's USB microphone; the
only missing piece was a profile that sends the hotkey the application plugin listens to.

## Open Questions

- **Desktop app is supported after all**: the installed app is OpenCode v2.4.1, and both
  `app.asar` and the `opencode` binary contain `gui-experimental`. The upstream GUI plugin API
  (`packages/plugin/src/gui/host-apis.ts`) exposes the composer: `text()`, `insert(text)`,
  `setText(text)`, `attach()`, `setModel()`, and UI registries whose sections include `prompt`.
  So the desktop can host a microphone button in the composer that inserts the transcript.
  The installed *types* package (`@opencode-ai/plugin` 1.3.17) simply lags behind the app.
- **HTTP route does not exist**: `POST /tui/append-prompt` is declared by the generated SDK and the
  old v1 docs, but the current server answers 405 for POST/PUT/PATCH on both running servers.
  Source confirms why: `tui.prompt.append` is an ephemeral event
  (`packages/schema/src/tui-event.ts`) consumed by
  `packages/tui/src/component/prompt/index.tsx`, with no public publisher endpoint. The daemon
  cannot push text over HTTP; only a TUI part can, through the prompt ref.

## User Scenarios & Testing *(mandatory)*

### User Story 0 - The deck key triggers the application's voice plugin (Priority: P1)

The user installs an OpenCode voice plugin and selects the matching deck profile. Holding the top key
emulates that plugin's hotkey, so the plugin records from the AU05 USB microphone and inserts text
into the prompt.

**Independent Test**: apply `opencode-voice`, press the top key, and confirm OpenCode's plugin starts
recording (`CTRL+R` by default for `@hxnnxs/opencode-voice`).

**Acceptance Scenarios**:

1. **Given** the `opencode-voice` profile, **When** the top key is pressed, **Then** `CTRL+R` is sent
   (the documented default of the plugin) and the app plugin starts capturing.
2. **Given** the plugin records from the system microphone, **When** the AU05 is the default input,
   **Then** the audio comes from the deck without involving the daemon's own STT.
3. **Given** the user prefers the built-in offline recognizer, **When** the `opencode` profile is
   applied instead, **Then** the top key runs the daemon's push-to-talk (Vosk/whisper/sherpa).
4. **Given** the plugin's hotkey differs, **When** the user edits the binding, **Then** only the
   shortcut value changes; the rest of the profile stays.

### User Story 1 - Dictate into OpenCode without focus (Priority: P1)

The user holds the deck's voice key, speaks, releases; the recognized text appears in the OpenCode
input field, ready to send.

**Independent Test**: with the plugin installed and the deck idle, publish a transcript through the
daemon API; the OpenCode prompt contains the text exactly once.

**Acceptance Scenarios**:

1. **Given** the daemon has a recognized transcript, **When** the plugin polls, **Then** it appends
   the text to the prompt via `tui.prompt.append`.
2. **Given** the same transcript revision, **When** the plugin polls again, **Then** it does not
   append a duplicate.
3. **Given** the user sends the prompt, **When** the next transcript arrives, **Then** it is appended
   as a new message.
4. **Given** OpenCode is not running, **When** the user dictates, **Then** the transcript stays on
   the clipboard path (no error, nothing lost).

### User Story 3 - The microphone badge sits in the OpenCode composer (Priority: P1)

The user sees the same microphone badge as in the local UI, above the OpenCode Desktop composer,
without switching windows. It shows what the deck is doing; it is not a button.

**Independent Test**: with the daemon running and the pill installed, start a voice capture through
the API; the pill reads "Запись", then "Распознавание", then "Текст готов".

**Acceptance Scenarios**:

1. **Given** `vibetool --install-opencode-plugin` ran and OpenCode Desktop restarted, **When** a
   session composer renders, **Then** the pill `vibetool-voice` appears in the composer pill row.
2. **Given** the daemon reports `recording`, **When** the pill polls, **Then** it shows «Запись»
   with the danger tone; `transcribing` shows «Распознавание», `ready` shows «Текст готов».
3. **Given** the daemon is stopped, **When** the poll fails, **Then** the pill reads «VibeTool не
   отвечает» and the renderer log carries one warning (no error toast).
4. **Given** the daemon is `ready` with a transcript, **When** the pill polls, **Then** it claims the
   text and it appears in the composer once; the other window's claim returns `null`.
5. **Given** the user clicks the pill, **Then** nothing is sent: the deck stays the only control.

### User Story 2 - One transcript, one delivery (Priority: P1)

Delivery is acknowledged so the clipboard notice and the plugin do not both show the same text.

**Independent Test**: after the plugin acks a revision, `GET /api/voice` reports it as delivered.

**Acceptance Scenarios**:

1. **Given** revision N is acked, **When** the daemon is asked for voice state, **Then** it reports
   `delivered: true` for N and no text for re-insertion.
2. **Given** a new transcript, **When** the plugin has not acked it, **Then** the text remains
   available for a short window (60 s) and then expires.

### Edge Cases

- The plugin must not append empty or whitespace-only transcripts.
- A transcript longer than 4000 characters is inserted in one append, not split.
- The daemon restarts while the plugin runs: the plugin reconnects on the next poll.
- Two OpenCode windows share the daemon: the first ack wins; the second sees `delivered: true`.

## Requirements *(mandatory)*

- **FR-001**: The catalog MUST expose `opencode-voice` and `opencode-voice-desktop`, identical to the
  OpenCode profiles except that the top key sends the voice plugin's hotkey (`CTRL+R`).
- **FR-002**: The profiles MUST NOT start the daemon's recognizer; recognition is the application
  plugin's job.
- **FR-003**: The existing `opencode` / `opencode-desktop` profiles MUST keep the built-in
  push-to-talk as the offline fallback.
- **FR-004**: The daemon MUST NOT call OpenCode HTTP endpoints: the `/tui/append-prompt` route is not
  served (405) and `tui.prompt.append` is an ephemeral event without a public publisher.
- **FR-005**: The document MUST explain that the AU05 USB microphone can be the system input for the
  application plugin, and that the deck key is the only control the tool provides.
- **FR-006**: All user-visible strings MUST exist in the three catalogs.
- **FR-007**: The daemon MUST expose `GET /api/voice` returning `{state, text, error}` to a desktop
  app on `oc://renderer`: Host check kept, Origin check waived for this read-only path, response
  carries `Access-Control-Allow-Origin: *`. `/api/state`, which carries the write token, MUST keep
  refusing that origin.
- **FR-008**: The plugin MUST be a GUI part (`./gui-experimental`) that adds one `ComposerPill` with
  id `vibetool-voice`, icon `outline-audio`, labels from its own `i18n` (ru/en), and polls at most
  once per 800 ms.
- **FR-009**: The plugin MUST stay visible while the daemon is unreachable, reading «VibeTool не
  отвечает», and MUST log the failure once to the renderer console; a hidden pill is
  indistinguishable from a missing plugin. It MUST NOT offer any action on click.
- **FR-010a**: The daemon MUST expose `POST /api/voice/claim` (Host-only, CORS `*`) that returns the
  ready transcript exactly once and returns the state to `idle`; a second call returns `null`.
- **FR-010b**: On a `ready` transcript the plugin MUST claim first and only then insert it into the
  current composer with `screen.composer.insert(text + " ")`, so two windows never insert twice.
- **FR-010**: Installation MUST be an explicit user command (`vibetool --install-opencode-plugin`)
  into `~/.config/opencode/plugins/vibetool-voice/`; the package MUST NOT write into the user's
  home from a maintainer script.
- **FR-011**: The plugin MUST report its window focus to `POST /api/focus` as
  `{"app":"opencode-desktop","focused":bool}`: on `focus`, `blur` and `pagehide`, once at setup,
  and as a 5 s heartbeat while `document.hasFocus()`. On focus it MUST also poll the voice
  endpoint immediately instead of waiting for the next 800 ms tick.
- **FR-012**: The daemon MUST keep the last focus report per app, treat a focused report older
  than 20 s as closed, and treat “never reported” as legacy `null`. The report is informational:
  it feeds the shell/tray status and MUST NOT gate push-to-talk. Recording stays global for every
  profile.
- **FR-013**: `POST /api/focus` MUST be Host-only with CORS `*`, no write token, a 4 KiB body
  cap, and MUST accept only a non-empty `app` string (≤64) and a boolean `focused`; `OPTIONS`
  MUST answer the preflight for that path only.

## Success Criteria *(mandatory)*

- **SC-001**: A published transcript appears in the OpenCode prompt exactly once (plugin test with a
  mocked SDK).
- **SC-002**: Re-polling the same revision appends nothing.
- **SC-003**: Acking hides the text within one poll interval and sets `delivered`.
- **SC-004**: With no plugin, the existing clipboard behaviour is unchanged (regression tests).
- **SC-005**: The daemon endpoint is covered by API tests, including the 60 s expiry.

## Verified against OpenCode 2.4.1

- `@opencode/plugin` 2.4.3 publishes the GUI SDK at `./gui`, and the app's `gui-experimental` loader
  evaluates CommonJS with a `require` shim for `@opencode/plugin/gui` and `solid-js`.
- `ComposerPill` (`packages/plugin/src/gui/registries.ts`) renders in the row above the session
  composer, beside the app's background-work and todo pills; `show()` is reactive and may return
  `undefined` to show nothing.
- Icon names come from a fixed union; it has no microphone glyph, so `outline-audio` is used.

## Verification Record

### 2026-12-03 — focus-gated push-to-talk

- The plugin reports `focus`/`blur`/`pagehide` and a 5 s heartbeat; on focus it polls the voice
  endpoint immediately, so a ready transcript no longer waits for the next 800 ms tick.
- With the desktop window blurred the daemon refuses to start push-to-talk and publishes
  `msg.voice.window_inactive`; terminal profiles stay global.
- Covered by `tests/test_runtime_api.py` (gate, 20 s staleness, endpoint and preflight) and
  `tests/plugin-pill.test.mjs` (focus events, heartbeat cleanup, re-poll on focus).

## Assumptions

- Verified against `@opencode-ai/plugin` 1.3.17 installed locally: `TuiPromptRef` exposes
  `current: TuiPromptInfo` (`{ input, mode?, parts }`), `set(prompt)`, `reset()`, `focus()`,
  `blur()`, `submit()`; a slot with `ref` (for example `session_prompt`) yields that reference.
- The installed package has no desktop (GUI) part, so this feature targets the terminal UI; the
  desktop app keeps the clipboard fallback.
- The plugin is distributed as a local directory under `~/.config/opencode/plugins/` with an
  `index.ts`; publishing to npm is out of scope.
- Text insertion does not send the message — the user still presses Enter, so a mis-transcription
  can be corrected.
- AU05 has no screen; the deck cannot show OpenCode status, only our own mic indicator.
