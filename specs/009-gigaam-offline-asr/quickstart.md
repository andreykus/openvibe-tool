# Quickstart: validate GigaAM

**Feature**: `009-gigaam-offline-asr`

Prerequisites: Ubuntu 24.04/24.10, the package installed, network for the first download, an
optional NVIDIA GPU. The device driver and the existing recognizers stay untouched.

## 0. Local ONNX worker (no catalogue, no PyTorch)

Use an already exported model with `manifest.json` (or the pinned YAML) and any Python with
`numpy` and `onnxruntime`:

```sh
python3 scripts/gigaam_worker.py \
  --model ~/.local/share/vibetool/models/gigaam-v3-rnnt-onnx-int8 \
  --mode onnx --device cpu \
  --audio ~/.local/share/vibetool/models/sherpa-onnx-small-zipformer-ru-2024-09-18/test_wavs/1.wav
```

Expected: `родион потапыч высчитывал каждый новый вершок углубления и давно определил про себя`
(no torch import, ~2 s including process start, ~550 MB RSS). The same command with `--mode runtime`
needs an environment containing `gigaam` and PyTorch.

## 1. Runtime-free install (recommended first check)

1. Open **Настройки → Голосовой ввод → Офлайн-распознаватели**.
2. Pick `GigaAM v3 (ru)`, mode **runtime-free**, device **CPU**.
3. Confirm the shown size; wait for download → checksum → unpack → sample test.
4. Click **Использовать** and dictate a Russian phrase with networking disabled.

Expected: the transcript comes from GigaAM; no network request during dictation; the row shows
installed and active; licence/source are visible.

## 2. Runtime mode

Repeat with mode **runtime** for the same model.

Expected: a separate environment is installed; the download is larger; the transcript is the same
for the same phrase. Switching back to runtime-free does not re-download the weights.

## 3. CPU/GPU switch (optional)

```sh
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
```

1. Enable the GPU option for `GigaAM v3 (ru)`.
2. Verify the product checks VRAM before downloading anything.
3. Transcribe the same recording as in CPU mode.

Expected: same text; settings and tray show CPU/GPU; switching back re-downloads zero model bytes.
On a 3 GB GTX 1050 the largest GigaAM entry must be refused for GPU with the required VRAM stated.

## 4. Failure paths

- **Checksum**: replace one model file with a truncated copy, restart the app and dictate. Expected:
  manifest error, no worker crash, the previous recognizer still works.
- **Disk**: point `XDG_DATA_HOME` at a small tmpfs and start an install. Expected: refusal before
  download with the free-space requirement.
- **No GPU**: run on a machine without NVIDIA and open the GPU option. Expected: hidden/disabled
  with an explanation; CPU install works.
- **No prerequisites**: hide the runtime environment's interpreter. Expected: actionable error;
  active engine unchanged.

## 5. Switching and removal

1. Install Vosk small-ru and GigaAM v3.
2. Switch between them; dictate after each switch.
3. Remove GigaAM; dictate again.

Expected: switching takes effect on the next push-to-talk press; removal deletes only GigaAM files;
Vosk keeps working; licence/attribution remains in the docs.
