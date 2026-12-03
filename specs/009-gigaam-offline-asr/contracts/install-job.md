# Contract: GigaAM install job

**Feature**: `009-gigaam-offline-asr`

Reuses the existing voice endpoints.

## Start

`POST /api/voice/install`

```json
{"model": "gigaam-v3-rnnt", "mode": "onnx", "device": "cpu"}
```

- Requires the existing write token.
- `model` must be a catalogue id; `mode` must be in its `modes`; `device` is `cpu` or `cuda`.
- `device: "cuda"` is refused with `400` when NVIDIA/VRAM is insufficient.
- Returns `{"ok": true}` and starts one background job.

## Status

`GET /api/voice/install`

```json
{
  "model": "gigaam-v3-rnnt",
  "mode": "onnx",
  "device": "cpu",
  "state": "verifying",
  "progress": 82,
  "message": "Unpacking the model",
  "error": null
}
```

States: `idle`, `running`, `verifying`, `ready`, `error`. Progress is monotonic within a job.

## Events

`/api/events` publishes:

- `voice_install` with the status object on every step;
- `{"voice_install": {"installed": {"model": "...", "mode": "...", "device": "...", ...}}}` after
  success, so the page can reload the catalogue.

## Failure rules

- Network, disk, checksum, layout, prerequisite or sample-test failure → `state: error` with a
  localized, actionable `error`; no installed manifest record.
- A second concurrent start → `400` with "installation already running".
- The active recognizer and its settings are untouched on every failure path.
