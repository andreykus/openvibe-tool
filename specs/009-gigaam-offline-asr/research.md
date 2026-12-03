# Research: GigaAM offline recognizer

**Feature**: `009-gigaam-offline-asr` | **Date**: 2026-12-03

## Source facts

GigaAM (`salute-developers/GigaAM`) is an MIT-licensed family of Russian/multilingual ASR models:

- Python ≥ 3.10 and `ffmpeg` are required by the reference implementation.
- Generations: v1, v2, v3, v4 (current, 2026/11) and multilingual / multilingual_v2; ASR decoders
  are CTC and RNNT, with end-to-end dual-head variants in v3/v4.
- Parameter scale: roughly 220M–780M; multilingual encoders 220M/600M.
- Distribution: PyTorch checkpoints and Hugging Face repositories (`ai-sage/GigaAM-*`).
- ONNX export is supported (`to_onnx`, `load_onnx`, `infer_onnx`), including streaming exports;
  Triton/TensorRT serving scripts are in the repository.
- GPU execution is through PyTorch CUDA or the ONNX Runtime/TensorRT path; the model files are the
  same weights, not a separate "GPU model".

Reference machine: NVIDIA GTX 1050 3 GB Max-Q, driver 535 (CUDA 12.2 ceiling). The smallest GigaAM
generation is expected to fit; the largest is likely too big for 3 GB in fp32.

## Decisions

### D1. Two execution modes, one mediator

- **Decision**: offer `runtime` and `runtime-free` installs per GigaAM model. Both surface the same
  `voice.backend = "gigaam"` contract and are selected only through the saved voice settings.
- **Rationale**: runtime mode is the reference implementation and supports the newest models; the
  runtime-free mode avoids the multi-gigabyte PyTorch stack for users who only need recognition.
- **Alternatives considered**: runtime-only (too heavy for a keyboard driver); runtime-free-only
  (loses the reference path and newest exports); a second package (version skew).

### D2. Runtime mode: dedicated GigaAM environment

- **Decision**: create `~/.local/share/vibetool/venvs/gigaam-runtime` with Python 3.10+ and install
  `gigaam` plus CPU PyTorch; a CUDA wheel is an opt-in extra for the GPU path.
- **Rationale**: keeps the heavy stack out of the system interpreter and the device runtime; the
  installer already knows how to create venvs for Vosk.
- **Alternatives considered**: system-wide pip (mutates the OS), bundling PyTorch in the `.deb`
  (hundreds of MB before models).

### D3. Runtime-free mode: ONNX export + small runner

- **Decision**: ship/download a pre-exported ONNX model and run it with a dedicated ONNX Runtime
  worker environment (`gigaam-onnx`), with no `gigaam` or `torch` import. `onnxruntime-gpu` is the
  optional GPU variant.
- **Rationale**: ONNX Runtime is an order of magnitude smaller than PyTorch, starts faster and is
  sufficient for inference; GigaAM publishes the export path.
- **Alternatives considered**: a hand-written C++ runner (out of scope, platform-specific);
  TensorRT-only (NVIDIA-only, no CPU fallback); reusing the runtime venv (defeats the purpose).

### D4. Worker protocol

- **Decision**: a shipped `scripts/gigaam_worker.py` runs in the selected environment with
  `--model <dir> --mode runtime|onnx --device cpu|cuda --audio <wav>` and prints the transcript on
  stdout; non-zero exit and stderr are reported as a generic backend failure.
- **Rationale**: mirrors the existing Vosk/Sherpa boundaries: the daemon only builds argv and reads
  stdout, so it never imports the heavy stack.
- **Alternatives considered**: a long-running socket service (more lifecycle state); an HTTP server
  (unnecessary port and auth).

### D5. Catalogue entries

- **Decision**: add three entries, all Russian-first:
  - `gigaam-v3-rnnt` — recommended; smallest current generation, CPU/ONNX friendly;
  - `gigaam-v4-rnnt` — best accuracy, large; CPU and optional GPU;
  - `gigaam-multilingual-v2-rnnt` — for users who dictate beyond Russian.
  Exact download sizes and SHA-256 values are pinned from the published artefacts when the plan is
  executed; the UI shows the pinned value, not an estimate.
- **Rationale**: one safe default, one quality option, one language option. More entries multiply
  downloads without adding a distinct user need.
- **Alternatives considered**: CTC-only (smaller but lower quality); exposing every generation.

### D6. Checksums and verification

- **Decision**: pin size + SHA-256 per artefact (Hugging Face LFS metadata where available); verify
  the downloaded file before extraction, verify the extracted manifest, then run one sample
  transcription through the chosen worker. Any mismatch removes the files and leaves the active
  recognizer untouched.
- **Rationale**: the spec's integrity and fail-safe requirements; large downloads are the most
  likely corruption point.
- **Alternatives considered**: HTTPS-only (does not detect truncation); sample-only (does not detect
  wrong weights).

### D7. GPU gate

- **Decision**: GPU is an explicit per-model opt-in. Detect NVIDIA via the driver, read available
  VRAM, compare with the entry's `vram_gb`, and refuse before installing if it does not fit. GPU
  uses the same weights; only the runtime/ONNX execution path changes. CPU remains default.
- **Rationale**: 3 GB is below the largest model; an accidental GPU install would fail at runtime.
- **Alternatives considered**: auto-detect and auto-enable (violates the consent/size requirement);
  GPU-only models (unnecessary duplication).

### D8. UI and API reuse

- **Decision**: reuse the existing `GET /api/voice/models` and `POST /api/voice/install` endpoints;
  extend the entries with `modes`, `vram_gb`, `license` and `source`; the voice settings show mode
  and device selectors plus the model list.
- **Rationale**: one install pipeline, one progress event stream, no new API surface.
- **Alternatives considered**: a separate GigaAM page (fragments the catalogue).

### D9. Licensing and attribution

- **Decision**: show the MIT licence and the upstream repository/Hugging Face source in the model
  row and in the docs; keep `THIRD_PARTY.md` updated.
- **Rationale**: MIT requires preserving the notice; users should know what they download.

## Resolved unknowns

No `NEEDS CLARIFICATION` remains: modes, model set, worker boundary, checksum policy, GPU scope and
CPU fallback are decided above. Exact artefact sizes/hashes are data pinned at implementation time,
not open design questions.

### D10. int8 ONNX artefact (measured 2026-12-03)

- **Decision**: distribute an int8 dynamically-quantised export of the v3 RNNT graphs
  (`MatMul`/`Gemm` only) and keep the fp32 export as the source for re-export. The worker
  reproduces the log-mel frontend and greedy RNNT decoding on NumPy + ONNX Runtime, so the
  runtime-free path never imports `gigaam` or PyTorch.
- **Why not quantise everything**: dynamic quantisation emits `ConvInteger` for the convolutional
  frontend, which the ONNX Runtime CPU EP does not implement; the whole graph then fails to load.
  Limiting quantisation to `MatMul`/`Gemm` keeps the graph portable while still shrinking the
  encoder from 845 MB to 304 MB.
- **Evidence** (same two Russian test wavs, CPU): fp32 and int8 produce identical text; the
  standalone worker runs in 1.94 s / 548 MB RSS on int8 versus 3.36 s / 1.4 GB on fp32. The
  `gigaam`-based ONNX path would still import PyTorch (1.7 GB + optional 2.7 GB CUDA libraries),
  so it does not deliver the runtime-free promise.
- **Manifest**: each model directory carries `manifest.json` with vocabulary, blank id, mel
  parameters and part filenames; the worker also parses the pinned YAML when the manifest is absent.
