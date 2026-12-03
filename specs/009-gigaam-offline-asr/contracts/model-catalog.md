# Contract: GigaAM model catalogue

**Feature**: `009-gigaam-offline-asr`

Served by `GET /api/voice/models` (same-origin, read-only).

## Entry

```json
{
  "id": "gigaam-v3-rnnt",
  "engine": "gigaam",
  "generation": "v3",
  "language": "ru",
  "label": "GigaAM v3 (ru)",
  "params": "220M",
  "size": "≈900 MB",
  "url": "https://…",
  "sha256": "<64 lowercase hex>",
  "modes": ["runtime", "onnx"],
  "recommended": true,
  "vram_gb": 2.0,
  "license": "MIT",
  "source": "https://github.com/salute-developers/GigaAM",
  "installed": false,
  "path": "/home/user/.local/share/vibetool/models/gigaam-v3-rnnt"
}
```

## Rules

- The response always contains Vosk/Sherpa entries too; GigaAM is additive.
- `sha256` is required for installability; the UI disables Download without it.
- `vram_gb` is the minimum free GPU memory; the UI hides/disables GPU when no NVIDIA device is
  detected or memory is lower.
- `size` is the pinned artefact size string, not an estimate.
- `license` and `source` are rendered next to the entry.
- `installed`/`path` describe the default installation only; the manifest may hold several modes.

## Errors

- The endpoint never returns a partial entry: a malformed catalogue fails the whole request with
  `{"error": "..."}` and the UI shows an actionable message.
