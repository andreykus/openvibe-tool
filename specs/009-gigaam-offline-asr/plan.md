# Implementation Plan: GigaAM offline recognizer

**Branch**: `009-gigaam-offline-asr` | **Date**: 2026-12-03 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/009-gigaam-offline-asr/spec.md`

**Note**: GigaAM is MIT-licensed. The device runtime stays standard-library-only; GigaAM runs as an
external worker behind the existing voice mediator.

## Summary

Add GigaAM as another on-demand offline recognizer. The catalogue gains GigaAM entries (recommended
Russian model plus an older/smaller alternative and a multilingual one). Each entry can be installed
in a **runtime** mode (dedicated Python environment with the GigaAM/PyTorch stack) or a
**runtime-free** mode (pre-exported ONNX model plus a small ONNX Runtime worker, no PyTorch/GigaAM
package). Every install is checksum-verified and sample-tested. GPU is an optional, consent-gated
NVIDIA/CUDA path that reuses the same weights; CPU is the default and fallback.

## Technical Context

**Language/Version**: driver Python 3.8+ (unchanged); external GigaAM workers Python 3.10+
(system 3.12 on the target), runtime mode with PyTorch, runtime-free mode with ONNX Runtime

**Primary Dependencies**: `gigaam` + `torch` + `ffmpeg` (runtime mode); `onnxruntime` + `numpy`
(runtime-free mode; `onnxruntime-gpu` for CUDA); no new dependency inside `vibetool/`

**Storage**: `~/.local/share/vibetool/models/gigaam-*` for weights/exports;
`~/.local/share/vibetool/venvs/gigaam-runtime` and `.../gigaam-onnx` for the two environments;
`~/.local/share/vibetool/gigaam/manifest.json` for checksums and installed modes; voice settings in
`~/.config/vibetool/config.json`

**Testing**: `pytest` for catalog entries, checksum validation, installer state machine, backend
argv and config migration/validation; optional live checks for CPU and CUDA; existing 184 Python
tests stay green

**Target Platform**: Ubuntu 24.04/24.10; CPU first, NVIDIA CUDA optional (reference GPU: GTX 1050
3 GB, driver 535)

**Project Type**: device-driver project with a voice backend and installer

**Performance Goals**: 10 s of Russian audio transcribed in ≤20 s on the CPU reference machine
(RTF ≤2) for the recommended model; GPU mode correctness-first, no fixed speed promise

**Constraints**: no model weights in the `.deb`; pinned HTTPS URLs and SHA-256; explicit consent for
large downloads; no network during recognition; daemon must not import `gigaam`, `torch` or
`onnxruntime`; GPU never default

**Scale/Scope**: three catalogue entries, two install modes, one optional GPU path, one worker
protocol, no desktop-shell changes

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Standard Library Only** — PASS. GigaAM is an external process; `vibetool/` gains no external
  import. The worker and its dependencies live in user-space environments managed by the installer.
- **II. Layered Device Pipeline** — PASS. The backend is a leaf behind `voice_backends`; it does not
  import device, gestures or runtime internals.
- **III. Single Config Schema** — PASS with migration. New `voice.gigaam_*` fields are added to
  `config.py` and `web/model.mjs` together, with defaults filled for existing files.
- **IV. Device Compatibility Evidence** — PASS. No protocol or device changes.
- **V. Automated Tests and Package Build Are the Gate** — PASS. Catalog, checksum, installer and
  backend logic get unit tests; the `.deb` build and ruff/Node gates remain mandatory.

No violations; no Complexity Tracking entries.

## Project Structure

### Documentation (this feature)

```text
specs/009-gigaam-offline-asr/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── model-catalog.md
│   ├── gigaam-worker.md
│   ├── install-job.md
│   └── voice-config.md
└── tasks.md              # created by /speckit.tasks
```

### Source Code (repository root)

```text
scripts/
└── gigaam_worker.py      # runs inside the external environment; imports gigaam/onnxruntime only there

vibetool/
├── voice_backends.py     # GigaAMBackend: reads voice.gigaam_* and builds the worker argv
├── voice_models.py       # GigaAM catalogue entries (sizes, URLs, SHA-256, modes, VRAM)
├── voice_install.py      # two install modes, checksum verification, sample test, GPU gate
├── config.py             # voice.gigaam_* fields, validation, migration defaults
└── server.py             # existing /api/voice/models and /api/voice/install endpoints

web/
├── index.html            # engine, mode, device and model rows
└── app.js                # catalogue rendering, mode/GPU selection, install progress

tests/
├── test_voice.py         # backend argv/mediator
├── test_voice_install.py # checksum/install modes/GPU gate
├── test_core.py          # config migration/validation
└── test_runtime_api.py   # install endpoints
```

**Structure Decision**: keep the existing voice architecture. `GigaAMBackend` is one more entry in
`BACKENDS`; the installer stays the single place that downloads and verifies models; the worker is
a shipped script executed only inside the external environment, never imported by the daemon.

## Phase 0: Research

See [research.md](./research.md). Decisions cover the two execution modes, the worker protocol,
checksum pinning, model catalogue, GPU gating and licensing.

## Phase 1: Design

See [data-model.md](./data-model.md), [contracts/](./contracts/), and [quickstart.md](./quickstart.md).

## Post-Design Constitution Check

- No new imports in `vibetool/`; GigaAM is executed as a subprocess.
- New config fields are mirrored in `web/model.mjs` with defaults/migration.
- Checksum/verification logic is unit-testable without network or GPU.
- The package still ships no model weights; size and licence are shown before consent.
- Result: PASS.
