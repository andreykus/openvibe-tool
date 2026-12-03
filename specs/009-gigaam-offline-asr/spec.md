# Feature Specification: GigaAM offline recognizer

**Feature Branch**: `009-gigaam-offline-asr`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description: "нужна проработка доп модели https://github.com/salute-developers/GigaAM"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Add GigaAM as a recognizer (Priority: P1)

A deck owner opens the voice settings and sees GigaAM next to the existing offline recognizers. They
choose the recommended Russian GigaAM model, confirm the download size, and wait for the progress
to finish. From that moment push-to-talk transcribes through GigaAM without any network access.

**Why this priority**: GigaAM is the strongest open Russian recognizer; users who want better
accuracy than the small Vosk model should not have to leave the product or install anything by hand.

**Independent Test**: from a machine with no GigaAM files, select the model, complete the download,
dictate a Russian phrase with networking disabled, and verify the transcript appears.

**Acceptance Scenarios**:

1. **Given** no GigaAM model is installed, **When** the user opens the recognizer catalogue, **Then**
   GigaAM is listed with its language, approximate size, licence and a recommended marker.
2. **Given** the user selects GigaAM, **Then** the product shows the download size and asks for
   confirmation before transferring anything large.
3. **Given** the download and verification complete, **When** the user dictates, **Then** the
   transcript comes from GigaAM and no network request is made during recognition.
4. **Given** GigaAM is active, **When** the user switches back to Vosk or Sherpa, **Then** the
   previous engine keeps working with its saved model and no re-download is needed.

---

### User Story 2 - Pick the model and how it runs (Priority: P2)

The user can choose between the newest Russian GigaAM generation and a lighter/older generation,
see the trade-off in size and expected accuracy, and decide how GigaAM runs: through a full
recognizer runtime or through a runtime-free package. A multilingual GigaAM entry is available for
users who dictate in more than Russian.

**Why this priority**: GigaAM ships several generations and sizes; a wrong default wastes gigabytes
or gives worse accuracy than expected.

**Independent Test**: the catalogue shows at least the recommended Russian model and one alternative,
each with size and language; selecting either produces a working transcript.

**Acceptance Scenarios**:

1. **Given** the catalogue, **Then** the recommended Russian model is preselected and marked as
   recommended, with at least one smaller or older alternative, and each entry shows whether it
   installs a runtime or runs without one.
2. **Given** a multilingual model is chosen, **When** the language field is not Russian, **Then** the
   product either uses it or explains that the selected model does not cover that language.
3. **Given** two GigaAM models are installed, **When** the user switches between them, **Then** only
   the active model is used and both remain on disk until explicitly removed.
4. **Given** the user prefers not to install a recognizer runtime, **When** they choose the
   runtime-free GigaAM entry, **Then** transcription works without the runtime stack and the
   catalogue states which prerequisites are still required.
5. **Given** both modes are available, **When** the user compares them, **Then** the product shows
   the download size and prerequisites for each before anything is installed.

---

### User Story 3 - Use the GPU when it helps (Priority: P3)

The user has an NVIDIA GPU and wants faster GigaAM transcription. They enable the optional GPU
mode; the product checks that the GPU and its memory can run the chosen model, installs the GPU
runtime/export instead of the CPU one, and keeps CPU as a fallback. The model weights are the same
files; only the execution path changes.

**Why this priority**: GPU is an optional acceleration, not a requirement; a wrong GPU attempt must
never make voice input worse or unavailable.

**Independent Test**: on a machine with an NVIDIA GPU, enable GPU mode for a model that fits VRAM,
transcribe the same recording as in CPU mode, and compare text; on a machine without a GPU, verify
the option is unavailable and CPU still works.

**Acceptance Scenarios**:

1. **Given** an NVIDIA GPU with enough memory for the chosen model, **When** the user enables GPU
   mode, **Then** the product installs the GPU runtime/export, verifies it with a sample, and uses
   it for the next dictation.
2. **Given** the GPU has less memory than the chosen model needs, **Then** the product refuses GPU
   mode for that model, states the memory requirement and keeps CPU active.
3. **Given** GPU mode is active, **When** the GPU becomes unavailable (driver reset, another process
   takes the memory), **Then** the next dictation falls back to CPU or reports a clear error without
   breaking the existing recognizer.
4. **Given** the user switches from GPU back to CPU, **Then** no model weights are re-downloaded and
   the next dictation uses CPU.
5. **Given** the machine has no NVIDIA GPU, **Then** the GPU option is hidden or disabled with an
   explanation and CPU remains the default.

---

### User Story 4 - Install and fail safely (Priority: P4)

Large downloads can fail, fill the disk, or run on a machine without the external prerequisites.
The product explains what is missing, keeps the current recognizer untouched, and lets the user
retry or remove downloaded data.

**Why this priority**: GigaAM is measured in hundreds of megabytes; a failed install must not break
voice input or leave orphaned files.

**Independent Test**: interrupt a download, fill the disk or remove the external prerequisite, and
verify the previous engine still transcribes and the error names the actual cause.

**Acceptance Scenarios**:

1. **Given** the download is interrupted, **Then** the active recognizer and its settings are
   unchanged and a retry continues from a clean state.
2. **Given** insufficient disk space, **Then** the install is refused before downloading with the
   required free space stated.
3. **Given** a missing external prerequisite, **Then** the install fails with a message naming it
   and the existing engines remain usable.
4. **Given** an installed GigaAM model, **When** the user removes it, **Then** its files are deleted
   and the active engine falls back to a still-installed recognizer or asks the user to choose one.

---

### Edge Cases

- The machine has no GPU: GigaAM still works on CPU; the product does not promise GPU speed.
- The recording is longer than the model's comfortable window (up to the existing 120 s limit):
  transcription still returns one text, splitting internally if needed.
- The model download is much larger than the free space: refuse before transfer.
- The model files are corrupted or partially extracted: verification fails, files are removed, the
  active engine is untouched.
- The user switches language to English while a Russian-only GigaAM model is active: the product
  warns or falls back instead of silently producing wrong text.
- GigaAM and another engine are installed: only one is active; the other stays available offline.
- The licence/attribution is requested: the product shows the model source and MIT licence.
- A second install is started while one runs: the second is refused with a clear message.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The recognizer catalogue MUST include GigaAM entries with engine, language, model
  generation, approximate download size, licence and a recommended marker.
- **FR-002**: The product MUST install GigaAM models on demand; no GigaAM weights may be bundled in
  the package.
- **FR-003**: Before a large download the product MUST show the size and require explicit
  confirmation.
- **FR-004**: GigaAM MUST run as an isolated recognizer runtime, separate from the device runtime;
  the device runtime MUST NOT depend on or import GigaAM libraries.
- **FR-005**: All downloads MUST use fixed HTTPS sources; user-supplied URLs MUST be rejected.
- **FR-006**: After installation, recognition MUST work fully offline, with no network request
  during dictation.
- **FR-007**: GigaAM MUST be selectable as the active recognizer through the existing backend
  setting, and its model location MUST be stored with the voice settings.
- **FR-008**: Switching to or from GigaAM MUST NOT modify other engines' models or settings.
- **FR-009**: Installation MUST verify the downloaded files and run one sample transcription before
  reporting success; a failed verification MUST remove the partial files.
- **FR-010**: The install MUST fail with an actionable message when the external prerequisite,
  network, disk space or model integrity is missing, and MUST leave the active engine unchanged.
- **FR-011**: The product MUST show the model's licence and source link before or after install.
- **FR-012**: The product MUST allow removing an installed GigaAM model and MUST handle the active
  engine falling back safely.
- **FR-013**: GigaAM MUST work on CPU-only machines; GPU acceleration is out of scope for this
  feature.
- **FR-014**: Recordings up to the existing 120 s limit MUST return one transcript; internal
  splitting is allowed.
- **FR-015**: All user-visible strings MUST exist in the Russian, English and Chinese catalogues.
- **FR-016**: GigaAM MUST offer two install modes: a **runtime mode** that installs the recognizer
  runtime and its libraries, and a **runtime-free mode** that uses a pre-packaged model with a
  standalone runner and requires no recognizer runtime stack.
- **FR-017**: Both modes MUST expose the same active-recognizer contract, so switching between a
  runtime model and a runtime-free model requires no restart and no re-download.
- **FR-018**: Every GigaAM install MUST verify the downloaded model against a pinned size and
  checksum before activation; a mismatch MUST remove the files and leave the previous recognizer
  active.
- **FR-019**: The catalogue MUST show the mode, download size and remaining prerequisites for each
  GigaAM entry; the runtime-free entry MUST NOT require the recognizer runtime stack.
- **FR-020**: Before each activation the product MUST verify the model manifest; a missing or
  corrupted file MUST produce an actionable error instead of a failed transcription.
- **FR-021**: If the chosen mode's prerequisites are unavailable, the product MUST offer the other
  mode with its size and prerequisite list instead of silently falling back.
- **FR-022**: GPU acceleration MUST be an explicit opt-in per installed model, separate from the
  runtime/runtime-free choice; the same model weights MUST be reused by both execution paths.
- **FR-023**: Before enabling GPU mode the product MUST detect the GPU and verify that its available
  memory covers the model's stated requirement; otherwise the option MUST be refused with the
  requirement shown and CPU kept active.
- **FR-024**: GPU mode MUST install only the GPU execution path (runtime or export), MUST verify it
  with a sample transcription, and MUST NOT re-download the model weights.
- **FR-025**: If the GPU becomes unavailable at runtime, the next dictation MUST either fall back to
  CPU or report an actionable error while keeping the previous recognizer usable.
- **FR-026**: The active execution path (CPU or GPU) MUST be visible in the voice settings and in
  the tray/status surface.
- **FR-027**: GPU support in this feature is limited to NVIDIA CUDA; other GPU vendors are out of
  scope for the first release.
- **FR-028**: GPU mode MUST never be installed by default or implicitly: the product MUST show the
  GPU path's download size and required disk/VRAM, require explicit consent, and keep CPU as the
  default for every model until the user opts in.

### Key Entities

- **Recognizer engine**: an offline transcription family (Vosk, Sherpa, GigaAM, whisper.cpp) with an
  id, capabilities and network requirement.
- **Model entry**: one downloadable model of an engine: id, generation, language, size, licence,
  source URL, recommended flag, installed state.
- **Install job**: one user-initiated download/verify operation with progress, error and the model
  it targets.
- **Active recognizer**: the engine and model path currently used for push-to-talk; exactly one at a
  time.
- **Transcript**: the text produced by the active recognizer and delivered through the existing
  voice pipeline.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A first-time user can select GigaAM, download it and obtain a Russian transcript
  without opening a terminal or a browser address bar.
- **SC-002**: On a 20-utterance Russian reference set, the recommended GigaAM model's word error
  rate is no worse than the installed Vosk small model.
- **SC-003**: On the reference CPU-only machine, a 10-second recording is transcribed in at most
  twice its duration.
- **SC-004**: 100% of interrupted/failed installs leave the previously active recognizer usable and
  its settings unchanged.
- **SC-005**: Users see the download size before consenting, and no GigaAM bytes are transferred
  without that consent.
- **SC-006**: Switching between two installed engines takes effect on the next push-to-talk press
  with no restart and no re-download.
- **SC-007**: Both GigaAM install modes produce a correct Russian transcript from the same offline
  recording.
- **SC-008**: The runtime-free mode installs without the recognizer runtime stack and occupies less
  disk than the runtime mode for the same model generation.
- **SC-009**: 100% of truncated or checksum-mismatched models are rejected before activation, with
  the previous recognizer still working.
- **SC-010**: For the same recording, GPU mode and CPU mode return the same transcript text.
- **SC-011**: 100% of GPU attempts on a device without CUDA or with insufficient VRAM are refused
  before installation, with CPU still usable.
- **SC-012**: Switching CPU ↔ GPU for an installed model re-downloads zero model bytes and takes
  effect on the next push-to-talk press.

## Assumptions

- GigaAM is MIT-licensed; weights are downloaded from the project's published sources, and the
  product shows attribution.
- GigaAM needs a separate runtime with Python 3.10+ and ffmpeg as external prerequisites; these are
  installed or checked by the recognizer installer, not by the device runtime.
- Recommended entry is the Russian GigaAM ASR generation that best fits the reference CPU and 3 GB
  GPU; the newest/highest-accuracy Russian generation and a multilingual model are offered as
  alternatives, subject to their published size.
- Models are large (hundreds of megabytes to a few gigabytes); they are never bundled in the `.deb`
  and always require user consent.
- CPU inference is the supported default; GPU acceleration is a later feature.
- Russian is the primary language; the multilingual entry is for users who dictate in other
  languages, and the product does not silently use a Russian-only model for another language.
- The existing push-to-talk, state machine and delivery pipeline stay unchanged; GigaAM only
  replaces the recognition step.
- The device runtime remains standard-library-only, as required by the project constitution; GigaAM
  is an external process behind the existing mediator.
- Runtime-free mode relies on the model export the GigaAM project publishes; the exact runner and
  packaging are decided in the plan, not in this specification.
- Model checksums are pinned in the catalogue; if the upstream project does not publish one, the
  product computes and stores the expected value on the first verified install.
- GPU mode is optional and NVIDIA/CUDA-only for the first release; the reference machine is a
  GTX 1050 3 GB, so the smallest GigaAM generation is expected to fit while the largest may not.
- GPU acceleration changes the execution path, not the model weights; it is optional, never the
  default, and CPU remains the guaranteed fallback. The GPU runtime/export is large (hundreds of
  megabytes to gigabytes), so its size is shown before consent.
- A GPU speed-up is not promised for every model/GPU pair; correctness and a safe fallback are the
  acceptance bar, not a fixed speed factor.
