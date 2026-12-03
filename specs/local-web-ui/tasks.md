# Tasks: Local Web Configuration UI

**Feature**: `specs/local-web-ui/` | **Status**: migrated — `[x]` means "present in code".

## Path Conventions

- Source: `vibetool/server.py`, `web/` (index.html, app.js, model.mjs, editors.mjs, scenes.mjs,
  follow.mjs, i18n.mjs, css, assets)
- Tests: `tests/test_runtime_api.py`, `tests/test_website.py`, `tests/browser-smoke.mjs`

## Phase 1: Server and security

- [x] T001 Bind `ThreadingHTTPServer` to `127.0.0.1` with reuse-address and daemon threads
- [x] T002 Generate a per-process write token and expose it through `/api/state`
- [x] T003 Enforce `Host` and `Origin` allowlists, refuse `Sec-Fetch-Site: cross-site`
- [x] T004 Require the write token on PUT/POST with constant-time comparison
- [x] T005 Emit `no-store`, `nosniff`, `X-Frame-Options: DENY` and a same-origin CSP on every response
- [x] T006 Reject chunked bodies, non-JSON content types, missing or >1 MiB lengths, short reads
- [x] T007 Disable request logging entirely

## Phase 2: API

- [x] T008 Implement `/api/state`, `/api/config`, `/api/presets`, `/api/applications`
- [x] T009 Implement `/api/windows` with 400 when X11 tooling is unavailable
- [x] T010 Implement `/api/capabilities` (uinput access, parec, whisper, session, paste policy)
- [x] T011 Implement `PUT /api/config` delegating to `runtime.save`
- [x] T012 Implement `/api/preview` (0–30 s lease) and `/api/cancel`
- [x] T013 Implement device endpoints: status query, lighting with read-back, refresh
- [x] T014 Implement `/api/voice/test` for the four voice operations
- [x] T015 Implement `/api/cli/launch` restricted to known tools and refused in simulation
- [x] T016 Implement `/api/simulate` control injection (simulation only)
- [x] T017 Serve static files from `web/` with traversal protection, `index.html` fallback and MIME detection
- [x] T018 Map handler errors to 400/500/connection-close without leaking traces

## Phase 3: Streaming and client

- [x] T019 Implement SSE `/api/events` with ids, heartbeats, `retry: 2000` and unsubscribe
- [x] T020 Implement the workspace matrix, control selection and per-gesture editors in `app.js`
- [x] T021 Implement dirty state, whole-document save and error notices
- [x] T022 Implement preset cards (`scenes.mjs`) and the follow-rules editor (`follow.mjs`)
- [x] T023 Implement the shortcut recorder and action form generation (`editors.mjs`)
- [x] T024 Implement zh/en catalogs and language switching without touching the draft (`i18n.mjs`)
- [x] T025 Implement config import/export in the UI

## Phase 4: Tests

- [x] T026 [P] State payload and UI shell served
- [x] T027 [P] Preset and hardware API boundaries (400 in simulation, read-back required)
- [x] T028 [P] Window listing and CLI launcher bounded to known tools
- [x] T029 [P] Host/Origin/token enforcement
- [x] T030 [P] Save, export and import through the API
- [x] T031 [P] Preview and simulation behaviour
- [x] T032 [P] SSE event delivery
- [x] T033 [P] Path traversal refused
- [x] T034 [P] Optional browser smoke test against a simulated daemon in real Chrome

## Gaps (not covered — tracked for follow-up)

- [ ] T035 [US3] Assert security headers (CSP, `no-store`, `nosniff`, `DENY`) in an API test
- [ ] T036 [US3] Test body rejections: >1 MiB, `text/plain`, chunked encoding, missing length
- [ ] T037 [US3] Test `Sec-Fetch-Site: cross-site` refusal independently of `Origin`
- [ ] T038 [US1] Test `OSError` → 500 generic message without filesystem paths
- [ ] T039 [US5] Add a zh/en key-parity assertion for `i18n.mjs`
- [ ] T040 [US2] Wire `browser-smoke.mjs` into CI (needs a Chrome install step)

## Dependencies & Execution Order

T035–T037 are security regressions waiting to happen and are cheap to add to `APITests`;
T040 requires CI changes in `check.yml` (see the packaging feature).

## Notes

- Nothing here was written by the migration.
- The API binds loopback only; untested header assertions are the main reason Principle V is
  PARTIAL for this feature.
