# Implementation Plan: OpenCode Voice-Plugin Integration

**Status**: implemented.

## Summary

OpenCode keeps its own voice plugins; the driver provides the trigger. Two extra presets send the
plugin hotkey (`CTRL+R`) from the top key, while the existing profiles keep the built-in offline
recognizer. No daemon-side STT for OpenCode, no HTTP injection.

## Constitution Check (v1.1.0)

- I. stdlib only — PASS.
- II. layered pipeline — PASS: only `presets.py` data changes.
- III. schema — PASS: no new fields.
- V. tests — PASS: preset and catalog tests.

## Changes

```text
vibetool/presets.py      opencode-voice, opencode-voice-desktop (top = CTRL+R)
locales/*.json          preset.opencode_voice*.{name,description}
tests/test_follow.py    variants send CTRL+R; built-in profiles unchanged
README.md               two profile families + AU05 USB microphone
```

## Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 | App plugin owns STT | Keeps the tool at the driver/application boundary |
| 2 | Deck key only | No new UI inside OpenCode; the device is the microphone button |
| 3 | Built-in Vosk stays as fallback | Works without any app plugin |
| 4 | No HTTP injection | Route returns 405 and is not part of the public protocol |
