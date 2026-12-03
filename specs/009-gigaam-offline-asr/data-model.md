# Data Model: GigaAM offline recognizer

**Feature**: `009-gigaam-offline-asr` | **Date**: 2026-12-03

## GigaAM catalogue entry

Extends the existing model catalogue entry; served by `GET /api/voice/models`.

| Field | Type | Rules |
|-------|------|-------|
| `id` | string | stable, unique, e.g. `gigaam-v3-rnnt` |
| `engine` | string | `"gigaam"` |
| `generation` | string | `v3`, `v4`, `multilingual_v2` |
| `language` | string | `ru` or `multi` |
| `label` | string | neutral product name, e.g. `GigaAM v3 (ru)` |
| `params` | string | approximate parameter count for display |
| `size` | string | pinned download size shown before consent |
| `sha256` | string | 64 hex chars; required before install |
| `url` | string | fixed HTTPS source |
| `modes` | array | `["runtime"]`, `["onnx"]` or both |
| `recommended` | boolean | exactly one recommended Russian entry |
| `vram_gb` | number | minimum GPU memory for the model; absent/0 means CPU-only entry |
| `license` | string | `MIT` |
| `source` | string | upstream repository / model page |

Validation rules:

- `sha256` must be exactly 64 lowercase hex characters; an entry without it cannot be installed.
- `modes` must be a non-empty subset of `runtime`/`onnx`.
- `size`, `url`, `license`, `source` are shown before the download confirmation.
- Only one entry may set `recommended: true` per language family.

## Voice settings (GigaAM fields)

Added to the existing `voice` object in `config.json`; defaults filled by migration.

| Field | Type | Rules | Default |
|-------|------|-------|---------|
| `backend` | string | existing enum, now includes `gigaam` | unchanged |
| `gigaam_mode` | string | `runtime` or `onnx` | `onnx` |
| `gigaam_device` | string | `cpu` or `cuda` | `cpu` |
| `gigaam_model` | string | absolute directory of the active model | `""` |
| `gigaam_python` | string | absolute interpreter of the selected environment | `""` |
| `gigaam_manifest` | string | absolute path to the installed-model manifest | `""` |

Rules:

- `gigaam_mode`/`gigaam_device` are ignored unless `backend == "gigaam"`.
- `gigaam_device = "cuda"` is rejected at save time when the catalogue entry has no GPU mode or no
  NVIDIA device is present.
- Empty `gigaam_model`/`gigaam_python` trigger auto-discovery of the default installed entry.
- Switching engine keeps these fields; they are not deleted.

## Installed-model manifest

Stored at `~/.local/share/vibetool/gigaam/manifest.json`, mode `0600`, atomic write.

| Field | Type | Meaning |
|-------|------|---------|
| `version` | integer | `1` |
| `models` | object | `id` → installed record |
| `models[id].sha256` | string | hash of the downloaded artefact |
| `models[id].mode` | string | `runtime` or `onnx` |
| `models[id].device` | string | `cpu` or `cuda` |
| `models[id].path` | string | extracted model directory |
| `models[id].environment` | string | interpreter used by the worker |
| `models[id].installed_at` | integer | epoch seconds |

Rules:

- A record is written only after checksum, manifest and sample-transcription checks pass.
- A failed install never writes a record; partial files are removed.
- Removing a model deletes its record and files; the active backend falls back or asks the user.
- Before each activation the manifest record is re-read; a missing path or hash mismatch produces
  an actionable error and does not start the worker.

## Install job

| Field | Type | Rules |
|-------|------|-------|
| `model` | string | catalogue id |
| `mode` | string | one of the entry's `modes` |
| `device` | string | `cpu` or `cuda`, validated against `vram_gb` and NVIDIA presence |
| `state` | enum | `idle`, `running`, `verifying`, `ready`, `error` |
| `progress` | integer | 0–100, monotonic within a job |
| `message` | string | localized human step |
| `error` | string or null | actionable cause; never a traceback |

Rules:

- One job at a time; a second start is refused.
- `device = cuda` requires NVIDIA detected and free VRAM ≥ `vram_gb`; otherwise refuse before
  transfer.
- The job verifies size → SHA-256 → extraction → manifest → sample transcription, in that order.

## State transitions

```text
idle → running (download) → verifying (hash/layout/sample) → ready
running/verifying → error (network, disk, hash, prerequisite, sample)
error → idle (user retry or dismiss)
ready → removed (explicit delete) → idle
```

GPU selection:

```text
cpu default ──opt-in──> cuda (detected + VRAM ok) ──unavailable──> error / automatic CPU fallback at next dictation
```
