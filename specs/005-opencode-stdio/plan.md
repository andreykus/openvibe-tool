# Implementation Plan: OpenCode stdio Bridge

**Branch**: `main` | **Date**: 2026-12-03 | **Spec**: `specs/005-opencode-stdio/spec.md`

## Summary

A new `exec` action lets a binding run a local helper, feed it a JSON document on stdin and read a
JSON reply from stdout. The shipped helper `scripts/opencode-ctl.py` maps `session.new`,
`session.compact` and `session.list` onto the OpenCode CLI (`opencode api`). No port, no token, no
focus dependency.

## Technical Context

**Language**: Python 3.8+ stdlib for the runner and the helper; ES modules for the editor fields.

**Dependencies**: none added; `opencode` is an external binary, as with the launchers.

**Storage**: action lives in `config.json` (`argv`, `payload`, `timeout_s`); no new fields elsewhere.

**Testing**: `tests/test_exec.py` — stub scripts for success/non-zero/timeout/oversize/payload/
simulation, and the helper against a fake `opencode` binary.

**Constraints**: no shell, 64 KiB stdout cap, 1–30 s timeout, errors expose the exception type only.

## Constitution Check (v1.1.0)

- I. Standard Library Only — PASS.
- II. Layered Device Pipeline — PASS: `actions.py` stays a leaf; the helper is a data-level script.
- III. Single Config Schema — PASS: `exec` is a new action type in the existing schema and the client
  mirror (`web/model.mjs`) validates it.
- IV. Device Compatibility Evidence — N/A.
- V. Tests and Package Build — PASS: 11 new tests; `build-deb.sh` ships the helper.

## Structure

```text
vibetool/config.py       exec validation (argv/payload/timeout_s)
vibetool/actions.py      _exec(): stdin payload, stdout cap, timeout
web/model.mjs           exec in ACTION_TYPES, validation, label
web/editors.mjs         argv/payload/timeout fields
web/app.js              palette entry
scripts/opencode-ctl.py stdin JSON -> opencode api -> stdout JSON
scripts/build-deb.sh    install the helper under /usr/lib/vibetool/helpers
tests/test_exec.py      runner and helper tests
```

## Key Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 | One-shot `exec`, not a persistent bridge | No supervisor, no framing bugs; latency ~100–300 ms is fine for commands |
| 2 | JSON on stdin, nothing on argv | Payloads stay out of process listings and shell history |
| 3 | stdout capped at 64 KiB | A runaway helper cannot exhaust memory |
| 4 | Helper maps to `opencode api` | Uses the tool's own API surface instead of guessing endpoints in the driver |
| 5 | Errors carry only the exception type | Payloads and API output may hold prompts or tokens |

## Complexity Tracking

`opencode api` operation paths depend on the server version; the helper documents the mapping and
fails with a structured error. The driver itself is unaffected.
