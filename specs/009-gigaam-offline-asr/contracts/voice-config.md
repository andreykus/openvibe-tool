# Contract: GigaAM voice settings

**Feature**: `009-gigaam-offline-asr`

Fields live in the existing `voice` object, saved atomically with the rest of the configuration.

| Field | Values | Default | Notes |
|-------|--------|---------|-------|
| `backend` | existing enum + `gigaam` | unchanged | choosing GigaAM does not erase Vosk/Sherpa fields |
| `gigaam_mode` | `onnx`, `runtime` | `onnx` | must be one of the installed model's modes |
| `gigaam_device` | `cpu`, `cuda` | `cpu` | `cuda` requires a detected NVIDIA device and VRAM |
| `gigaam_model` | absolute path or `""` | `""` | empty → auto-discover the default installed model |
| `gigaam_python` | absolute interpreter or `""` | `""` | empty → discover the default environment |
| `gigaam_manifest` | absolute path or `""` | `""` | empty → default manifest path |

## Validation

- Unknown `gigaam_*` keys are rejected.
- `gigaam_mode`/`gigaam_device` outside the enums are rejected.
- `gigaam_device = "cuda"` is rejected when no installed record for the active model has a CUDA
  environment.
- Paths must be absolute and contain no NUL.
- Existing files migrate by filling the defaults; no binding, profile or model data is touched.

## Runtime behaviour

- If `backend == "gigaam"` and the model/environment is missing, the daemon reports a clear error
  and does not fall back silently to another engine.
- If `device == "cuda"` fails at runtime, the worker exits `3`; the mediator retries once with CPU
  and reports the actual path in the voice error/status.
