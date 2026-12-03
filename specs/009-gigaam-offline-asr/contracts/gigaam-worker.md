# Contract: GigaAM worker

**Feature**: `009-gigaam-offline-asr`

The worker is a shipped script executed by the mediator inside the selected external environment.
The device runtime never imports it.

## Invocation

```text
gigaam_worker.py --model <dir> --mode runtime|onnx --device cpu|cuda --audio <wav>
```

| Argument | Rules |
|----------|-------|
| `--model` | absolute existing directory containing the model artefacts |
| `--mode` | `runtime` (GigaAM/PyTorch) or `onnx` (ONNX Runtime) |
| `--device` | `cpu` or `cuda`; the installer already validated CUDA/VRAM |
| `--audio` | absolute 16 kHz mono s16 WAV path |

## Output

- stdout: exactly the transcript text, UTF-8, no JSON, no logs.
- stderr: diagnostics only; the mediator reports a generic failure and never echoes it to the UI.
- exit `0`: success (empty stdout is a valid "no speech" result).
- exit non-zero: recognizer failure; the daemon reports the existing "transcription failed" notice.
- exit `3`: CUDA requested but unavailable at runtime; the mediator may retry once with `--device
  cpu` and must surface which path ran.

## Limits

- Runs until the configured transcription timeout; the mediator kills the process group on timeout.
- Must not write outside the model directory, the audio temp directory or stdout/stderr.
- Must not perform network access.
