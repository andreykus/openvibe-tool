# Implementation Plan: Local Web Configuration UI

**Branch**: `main` (migrated) | **Date**: 2026-12-02 | **Spec**: `specs/local-web-ui/spec.md`

**Input**: Existing implementation in `vibetool/server.py` and `web/`, reverse-engineered.

## Summary

A `ThreadingHTTPServer` on loopback serving a static ES-module UI and a small JSON API, with an
SSE stream for live feedback. Security is layered: loopback bind, Host/Origin checks,
cross-site fetch refusal, per-process write token, strict body parsing, CSP, and no request
logging. The UI holds a full config draft, validates with `model.mjs`, and saves the whole
document.

## Technical Context

**Language/Version**: Python 3.8+ (`http.server`), ES modules in the browser (no build step)

**Primary Dependencies**: stdlib only — `http.server`, `hmac`, `secrets`, `json`, `mimetypes`,
`queue`, `socket`, `subprocess`, `pathlib`, `urllib.parse`.

**Storage**: none server-side beyond the config file; the browser holds a draft.

**Testing**: `tests/test_runtime_api.py` (`APITests`), `tests/test_website.py`,
`tests/browser-smoke.mjs` (Node 22 + local Chrome, optional).

**Target Platform**: any browser against `127.0.0.1`; UI is Wayland-agnostic.

**Constraints**: loopback only, no CORS, no logs, ≤1 MiB bodies, 5 s socket timeouts, CSP
`default-src 'self'`.

**Scale/Scope**: `server.py` 200 lines, `web/` ~1590 lines across 10 files, ~240 lines of API
tests, 415-line browser smoke test.

## Constitution Check

*GATE: evaluated against v1.0.0.*

- **I. Standard Library Only** — PASS: `http.server` and friends; no FastAPI/Flask; the frontend is
  static ES modules.
- **II. Layered Device Pipeline** — PASS: `server.py` talks to `runtime` only; hardware access goes
  through runtime methods (`read_device_status`, `set_lighting`), never to `device.py` directly.
  Lazy imports for `applications`, `presets`, `follow`, `cli_terminal`.
- **III. Single Config Schema** — PASS with a shared dependency: the UI validates through
  `web/model.mjs` and the daemon re-validates on PUT; parity gap tracked in the config feature.
- **IV. Device Compatibility Evidence** — N/A.
- **V. Tests and Package Build** — PARTIAL: host/origin/token, traversal, SSE, simulation
  boundaries and save/export/import are covered; CSP headers, body-size limits, CSRF via
  `Sec-Fetch-Site`, i18n completeness and handler error mapping are not asserted.

## Project Structure

### Documentation (this feature)

```text
specs/local-web-ui/
├── spec.md
├── plan.md
└── tasks.md
```

### Source Code (repository root)

```text
vibetool/
└── server.py     # Server (ThreadingHTTPServer), Handler: security, reads, writes, SSE

web/
├── index.html    # shell, nav, pages
├── app.js        # workspace rendering, API client, save/dirty state
├── model.mjs     # schema mirror, validation, inheritance
├── editors.mjs   # action editors, shortcut recorder
├── scenes.mjs    # preset cards
├── follow.mjs    # per-application rules editor
├── i18n.mjs      # zh/en catalogs
├── style.css, workbench.css
└── assets/studio/vibetool.png

tests/
├── test_runtime_api.py   # APITests: state, save, presets, hardware, host/token, SSE, traversal
├── test_website.py       # website action validation and dispatch
└── browser-smoke.mjs     # optional end-to-end in a real browser
```

## Phase 1 — Serve and guard (implemented)

1. `Server` binds `127.0.0.1:<port>`, keeps `allowed_hosts`/`allowed_origins`, generates a
   `secrets.token_urlsafe(32)` write token.
2. `_secure()` enforces `Host`, `Origin`, `Sec-Fetch-Site`, and (for writes) the token via
   `hmac.compare_digest`.
3. `_send()` sets JSON content type, `no-store`, `nosniff`, `DENY`, and the CSP.
4. `_body()` rejects chunked bodies, non-JSON content types, missing/oversized lengths, short
   reads and non-object JSON, with a 5 s read timeout.

## Phase 2 — API surface (implemented)

5. Reads: `/api/state` (adds token), `/api/config`, `/api/presets`, `/api/applications`,
   `/api/windows` (400 on unavailable), `/api/capabilities`, `/api/events`.
6. Writes: `PUT /api/config`, `POST /api/preview`, `/api/cancel`, `/api/device/status`,
   `/api/device/lighting`, `/api/device/refresh`, `/api/cli/launch`, `/api/voice/test`,
   `/api/simulate`.
7. Error mapping: `ValueError/KeyError/TypeError/AttributeError` → 400 with the message;
   `OSError` → 500 generic; client disconnects close quietly.
8. Static files resolved under `web/`, traversal refused, `/` → `index.html`, MIME from
   `mimetypes`.

## Phase 3 — Streaming and client (implemented)

9. `_events()`: subscribes to the bus, sends `retry: 2000`, writes events with ids or a heartbeat,
   unsubscribes in `finally`.
10. `web/app.js`: page routing, matrix rendering, dirty state, `quickSave()` helper,
    `api()` wrapper attaching the token, notices for errors.
11. `editors.mjs`/`scenes.mjs`/`follow.mjs`: action editors, preset cards, follow rules.
12. `i18n.mjs`: zh/en catalogs; `setupLanguage()` applies them without touching the draft.

## Key Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 | stdlib `http.server` + threads | No ASGI dependency; the load is one local page |
| 2 | Per-process write token in `/api/state` | A random token is the cheapest CSRF defense that survives DNS rebinding |
| 3 | Host + Origin + `Sec-Fetch-Site` checks | Layered defense; each alone has bypasses |
| 4 | CSP `default-src 'self'` | The page has no legitimate external resources |
| 5 | No request logging | URLs and bodies may embed user text and tokens |
| 6 | SSE instead of WebSocket | Simpler, auto-reconnects, no extra protocol |
| 7 | Whole-document PUT | The config is small; partial patches invite schema drift |
| 8 | Native browser validation via `model.mjs` | Instant feedback without a second API round trip |
| 9 | Bilingual catalog with Chinese default | Matches the project's audience while staying portable |

## Complexity Tracking

| Item | Status | Notes |
|------|--------|-------|
| CSP / security headers | **Untested** | No test asserts header values |
| Body-size and content-type rejection | **Untested** | Code exists; no test for 1 MiB+ or `text/plain` |
| `Sec-Fetch-Site` refusal | **Untested** | Only Host/Origin covered |
| Handler error mapping (500 vs 400) | **Partial** | 400 paths tested; `OSError` → 500 not |
| i18n completeness (zh/en parity) | **Untested** | No key-parity check |
| Browser smoke test in CI | **Not wired** | Runs manually; requires Chrome |

No constitution violations. The security-heavy untested areas are the priority follow-ups in
`tasks.md`.
