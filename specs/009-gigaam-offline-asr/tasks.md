# Tasks: GigaAM offline recognizer

**Input**: Design documents from `/specs/009-gigaam-offline-asr/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`

**Tests**: Included; the plan and constitution require unit coverage for catalogue, checksums,
installer and backend logic.

**Organization**: Tasks are grouped by user story. US1 is the MVP; US2 adds the runtime mode, US3 the
optional GPU path, US4 the fail-safe install/removal.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no incomplete dependency)
- **[Story]**: `[US1]`…`[US4]`; omitted for setup, foundational and polish
- Every task names the exact file(s) it changes

## Phase 1: Setup (Shared Infrastructure)

- [ ] T001 Add GigaAM constants and the three catalogue placeholders in `vibetool/voice_models.py`
- [x] T002 Add the external worker skeleton `scripts/gigaam_worker.py` with `--model/--mode/--device/--audio`
- [x] T003 [P] Add GigaAM strings to `locales/ru.json`, `locales/en.json`, `locales/zh.json`
- [x] T004 [P] Add GigaAM MIT attribution and upstream links to `THIRD_PARTY.md`
- [ ] T005 [P] Add a test fixture path for a short Russian WAV in `tests/fixtures/` (or document silence verification)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: config, catalogue, installer core, backend and API shared by all stories.

- [x] T006 Add `voice.gigaam_mode`, `voice.gigaam_device`, `voice.gigaam_model`, `voice.gigaam_python`, `voice.gigaam_manifest` and `backend = "gigaam"` to `vibetool/config.py` with defaults/migration per `data-model.md` `Voice settings (GigaAM fields).gigaam_mode`, `.gigaam_device`, `.gigaam_model`, `.gigaam_python`, `.gigaam_manifest`, `.backend`
- [ ] T007 Mirror the new fields and defaults in `web/model.mjs`; keep `tests/model.test.mjs` and `tests/test_core.py` green
- [ ] T008 Populate the catalogue entries (`gigaam-v3-rnnt`, `gigaam-v4-rnnt`, `gigaam-multilingual-v2-rnnt`) with pinned `sha256`, `size`, `modes`, `vram_gb`, `license`, `source` per `data-model.md` `GigaAM catalogue entry.sha256`, `.modes`, `.vram_gb`, `.license`, `.source`, `.recommended`
- [ ] T009 Implement checksum + archive extraction + manifest writing in `vibetool/voice_install.py` per `data-model.md` `Installed-model manifest.models[id].sha256`, `.mode`, `.device`, `.path`, `.environment`, `.installed_at`
- [x] T010 Implement `GigaAMBackend` in `vibetool/voice_backends.py`: build worker argv, read stdout, map exit 3, add to `BACKENDS` per `contracts/gigaam-worker.md`
- [ ] T011 Extend the install API in `vibetool/server.py`/`vibetool/runtime.py` to accept `mode` and `device`, and expose them in the job status per `contracts/install-job.md`
- [x] T012 [P] Add `tests/test_voice.py` cases for GigaAM catalog presence, backend argv and exit-code mapping
- [ ] T013 [P] Add `tests/test_voice_install.py` cases for checksum success/failure, manifest write and partial cleanup

**Checkpoint**: config, catalogue, installer core, backend and API exist; stories can start.

---

## Phase 3: User Story 1 - Add GigaAM as a recognizer (Priority: P1) 🎯 MVP

**Goal**: install a runtime-free GigaAM model on demand and dictate offline.

**Independent Test**: from no GigaAM files, install `gigaam-v3-rnnt` in `onnx`/`cpu` mode, dictate
with networking off, verify the transcript and that no network request is made.

- [ ] T014 [US1] Implement the runtime-free download path (ONNX artefacts + `onnxruntime` environment) in `vibetool/voice_install.py`
- [x] T015 [US1] Implement worker ONNX inference in `scripts/gigaam_worker.py` (model load, audio read, stdout text)
- [ ] T016 [US1] Auto-configure `voice.backend = "gigaam"` and the model/environment paths after a successful install
- [ ] T017 [US1] Render GigaAM rows with Download/Use and install progress in `web/app.js`/`web/index.html`
- [ ] T018 [P] [US1] Add `tests/test_voice_install.py` coverage for the ONNX download→verify→ready transition
- [ ] T019 [US1] Run `quickstart.md` §1 (runtime-free install + offline dictation) and record the result

**Checkpoint**: US1 delivers a working GigaAM recognizer without the heavy runtime.

---

## Phase 4: User Story 2 - Pick the model and how it runs (Priority: P2)

**Goal**: choose between runtime and runtime-free, and between model generations, without
re-downloading weights.

**Independent Test**: install one model in `onnx` mode, switch the same model to `runtime` mode,
and verify no model weights are transferred and the transcript is unchanged.

- [ ] T020 [US2] Implement the runtime environment path (`gigaam` + CPU PyTorch) in `vibetool/voice_install.py`
- [x] T021 [US2] Implement worker runtime inference in `scripts/gigaam_worker.py`
- [ ] T022 [US2] Add the mode selector, size and prerequisite display to the voice settings UI
- [ ] T023 [US2] Reuse an existing model directory when switching modes and only install the missing execution path
- [ ] T024 [US2] Handle language mismatch for the multilingual entry (warn or refuse) in `web/app.js`
- [ ] T025 [P] [US2] Add tests for mode selection, runtime argv and zero-weight switch behaviour
- [ ] T026 [US2] Run `quickstart.md` §2 (runtime mode) and record install size/time and transcript parity

**Checkpoint**: both execution modes work and are switchable per model.

---

## Phase 5: User Story 3 - Use the GPU when it helps (Priority: P3)

**Goal**: optional NVIDIA/CUDA acceleration with a VRAM gate and CPU fallback.

**Independent Test**: on the GTX 1050, enable GPU for a model whose `vram_gb` fits, compare the
transcript with CPU; verify a larger model is refused before any download.

- [ ] T027 [US3] Implement NVIDIA detection + free-VRAM query (no new dependency in `vibetool/`) and a pure decision function in `vibetool/voice_install.py` per `data-model.md` `GigaAM catalogue entry.vram_gb`, `Voice settings (GigaAM fields).gigaam_device`
- [ ] T028 [US3] Implement the GPU execution-path install (CUDA PyTorch or `onnxruntime-gpu`) in `vibetool/voice_install.py`
- [ ] T029 [US3] Add the opt-in GPU toggle, disabled/refused states and active device display to `web/app.js`
- [ ] T030 [US3] Implement worker exit `3` on CUDA failure and a single CPU retry in `vibetool/voice_backends.py`
- [ ] T031 [P] [US3] Add tests for VRAM refusal, no-GPU refusal and CUDA→CPU fallback
- [ ] T032 [US3] Run `quickstart.md` §3 on the reference GPU and record the result

**Checkpoint**: GPU is opt-in only, gated by VRAM, and CPU remains the fallback.

---

## Phase 6: User Story 4 - Install and fail safely (Priority: P4)

**Goal**: large downloads never break the active recognizer; removal is safe.

**Independent Test**: corrupt a model file, fill the disk and remove an active model; the previous
recognizer keeps working or the user is asked to choose one.

- [ ] T033 [US4] Add free-disk checks and consent sizes before transfer in `vibetool/voice_install.py`
- [ ] T034 [US4] Complete checksum/layout/sample verification and partial cleanup per `data-model.md` `Install job.state`, `.progress`, `.error`
- [ ] T035 [US4] Verify the manifest before each activation in `vibetool/voice_backends.py`
- [ ] T036 [US4] Implement model removal (files + manifest record) and active-engine fallback
- [ ] T037 [P] [US4] Add tests for corruption, insufficient disk, missing prerequisite and removal
- [ ] T038 [US4] Add actionable UI errors for disk/checksum/prerequisite failures in `web/app.js`
- [ ] T039 [US4] Run `quickstart.md` §4–§5 and record the results

---

## Phase 7: Polish & Cross-Cutting Concerns

- [ ] T040 [P] Document GigaAM in `README.md`: modes, sizes, GPU limits, licence, removal
- [x] T041 [P] Ensure the package ships `scripts/gigaam_worker.py` and no model weights in `scripts/build-deb.sh`
- [ ] T042 Run the full gate: `pytest`, `ruff check .`, `node --test tests/*.mjs`, `desktop` typecheck/tests, `./scripts/build-deb.sh`
- [ ] T043 Update `specs/009-gigaam-offline-asr/quickstart.md` with any observed differences and commit

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies.
- **Foundational (Phase 2)**: depends on Setup; blocks all stories.
- **US1 (Phase 3)**: depends on Foundational — MVP.
- **US2 (Phase 4)**: depends on Foundational and reuses US1's download/manifest.
- **US3 (Phase 5)**: depends on US2 (needs both execution paths) and on the GPU decision helper.
- **US4 (Phase 6)**: depends on the installer core; can run alongside US1–US3 for error paths.
- **Polish (Phase 7)**: after the desired stories.

### User Story Dependencies

- **US1**: standalone; runtime-free path only.
- **US2**: needs the manifest/weight reuse from US1, adds runtime.
- **US3**: needs US2 for the runtime path and US1 for the ONNX path.
- **US4**: independent of GPU; needs the installer state machine.

### Parallel Opportunities

- Setup: T003, T004, T005.
- Foundational: T012/T013 alongside T008–T011.
- US1: T018 alongside T014–T017.
- US2: T025 alongside T020–T024.
- US3: T031 alongside T027–T030.
- US4: T037 alongside T033–T036.
- Polish: T040/T041.

### Suggested MVP

US1 only: T001–T019. A user can install the runtime-free GigaAM model and dictate offline; stop and
validate before adding the runtime and GPU paths.

## Implementation Strategy

1. Setup + Foundational — catalogue, config, worker boundary, checksums.
2. US1 — runtime-free ONNX path; validate quickstart §1.
3. US2 — runtime path and mode switching; validate §2.
4. US3 — optional GPU; validate §3.
5. US4 — failure/removal safety; validate §4–§5.
6. Polish — docs, packaging, full gate.

## Notes

- The device runtime stays standard-library-only; all GigaAM imports are inside the external worker.
- Model weights are never committed or bundled; only pinned hashes and URLs.
- GPU is never default; every GPU install requires explicit consent and a VRAM check.
