# Implementation Plan: Russian Localization

**Branch**: `001-russian-localization` | **Date**: 2026-12-02 | **Spec**: `specs/001-russian-localization/spec.md`

**Input**: Feature specification from `/specs/001-russian-localization/spec.md`

## Summary

Replace the current "Chinese string as key" UI dictionary with three catalog files (`zh`, `en`,
`ru`) keyed by stable ASCII identifiers, served by the daemon and read by both Python and the
browser from one location. Add an application-level language setting persisted in a separate
settings file, applied live to interface text and to messages the daemon emits. Translate presets
via the same catalogs, then replace the Chinese documentation with Russian.

## Technical Context

**Language/Version**: Python 3.8+ (stdlib only), vanilla ES modules, JSON catalogs

**Primary Dependencies**: none added — `json`, `os`, `re`, `pathlib` for Python; `fetch` for the
browser. No i18n library, no bundler, per constitution Principle I.

**Storage**: `$XDG_CONFIG_HOME/vibetool/settings.json` (new; atomic write, mode 0600) holding
`{"language": "ru" | "en" | "zh"}`. The deck configuration file is untouched.

**Testing**: `python3 -m unittest discover -s tests` (catalog parity, plural selection, settings
persistence, API contract, no-CJK scan) and `node --test tests/model.test.mjs` plus a new
`tests/i18n.test.mjs` (catalog key parity, usage scan). Existing tests that assert Chinese preset
labels must be updated to assert keys.

**Target Platform**: Linux desktop (the browser UI and the daemon share the catalog files)

**Project Type**: single Python package + static web UI inside one repository

**Performance Goals**: catalog load under 50 ms (files are a few hundred KB at most); language switch
applies without a page reload or an application restart; no measurable effect on the 10 ms input
loop (translation happens only when a message is emitted).

**Constraints**: offline; no network calls; the `.deb` must ship the catalogs; missing keys fall back
`ru → en → key name`; technical terms and identifiers stay English (FR-006, FR-012).

**Scale/Scope**: ~586 UI string literals today, 6 Python modules emitting Chinese messages, 5 docs
files, 3 locales, one new settings file, two new HTTP endpoints, one new browser request.

## Constitution Check

*GATE: evaluated against v1.0.0.*

- **I. Standard Library Only** — PASS: JSON catalogs and stdlib `json`; no gettext/ICU/Babel
  dependency. Russian plural selection is a small local function, not a library.
- **II. Layered Device Pipeline** — PASS: a new `vibetool/i18n.py` is a leaf utility (stdlib only),
  imported by `server.py`, `runtime.py`, `voice.py`, `follow.py`, `cli_terminal.py`,
  `presets.py`; it never imports device or runtime code, so no upward dependency is introduced.
- **III. Single Config Schema, Mirrored on the Client** — PASS, and deliberately preserved: the
  language lives in a **separate settings file**, so `config.json` and `web/model.mjs` are not
  touched. The catalog is a new shared artifact with exactly one source (JSON files), which removes
  a class of drift rather than adding one.
- **IV. Device Compatibility Evidence** — N/A (no protocol bytes).
- **V. Tests and Package Build** — PASS by design if the gates below are written: catalog parity
  (every key in every locale), a scan for CJK literals left in user-facing code, plural selection,
  settings atomic write, the settings API contract, and a live language switch affecting daemon
  messages. Packaging must copy `locales/` into the `.deb`.

**Post-design re-check**: the design adds one new module, one settings file and two endpoints; no
principle is weakened. The only schema-adjacent change (settings) is outside the deck configuration,
so Principle III's mirroring obligation does not extend to it — the settings schema is small enough
to keep in one place (server + `settings.json`), and the UI never writes it directly except through
the API.

## Project Structure

### Documentation (this feature)

```text
specs/001-russian-localization/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── i18n-api.md
│   └── catalog-schema.md
└── tasks.md            # produced by /speckit.tasks
```

### Source Code (repository root)

```text
locales/
├── zh.json             # source language, migrated from web/i18n.mjs keys
├── en.json
└── ru.json

vibetool/
├── i18n.py             # NEW: catalog loading, t(), plural_ru(), language resolution
├── settings.py         # NEW: SettingsStore (atomic, 0600) for {"language": ...}
├── server.py           # serve /locales/<lang>.json, GET/PUT /api/settings, translate messages
├── runtime.py          # notices/errors through t(); language applied live
├── voice.py            # voice state errors through t()
├── follow.py           # availability/error reasons through t()
├── cli_terminal.py     # launch errors through t()
├── presets.py          # preset names/descriptions become catalog keys
└── text_helper.py      # fallback messages through t()

web/
├── i18n.mjs            # rewritten: fetch catalog, apply by data-i18n and by key lookups
├── app.js              # Chinese literals replaced by keys; notice() translates keys
├── editors.mjs
├── scenes.mjs
└── follow.mjs

packaging/
└── (build script copies locales/ to /usr/lib/vibetool/locales)

docs/
├── advanced-setup.md   # Chinese → Russian (content replaced, filenames kept)
├── auto-follow.md
├── fcitx5-vinput.md
└── ../README.md

tests/
├── test_i18n.py        # NEW: parity, plural, fallback, no-CJK scan
├── test_settings.py    # NEW: settings store + API
├── i18n.test.mjs       # NEW: browser catalog usage parity
└── (existing tests updated where they assert Chinese labels)
```

**Structure Decision**: single project, new top-level `locales/` directory shared by Python and the
browser. Placing catalogs outside both `vibetool/` and `web/` makes the single-source rule literal:
neither side owns the file, both read the same bytes (in development from the repo, in the `.deb`
from `/usr/lib/vibetool/locales`).

## Phases

### Phase A — Catalog foundation

1. `vibetool/i18n.py`: load `locales/*.json` once, expose `t(key, **params)`, `plural(key, n)`,
   `resolve_language(lang_env)` (system locale → available → project default `ru`).
2. `vibetool/settings.py`: `SettingsStore` reading/writing `settings.json` (temp → fsync → replace,
   mode 0600, atomic like `ConfigStore`), defaulting to the resolved system language.
3. Extract every string currently in `web/i18n.mjs` into `locales/zh.json` (Chinese text unchanged)
   with stable ASCII keys; produce `en.json` from the existing English values; author `ru.json`.
4. Extract Chinese literals from `app.js`, `editors.mjs`, `scenes.mjs`, `follow.mjs` into the
   catalogs (some are user-facing notices, some are validation messages).

### Phase B — Daemon messages

5. Replace Chinese literals in `server.py`, `runtime.py`, `voice.py`, `follow.py`,
   `cli_terminal.py`, `text_helper.py` with `t(...)` calls; keep technical details out of messages
   and parameters inside them.
6. `presets.py`: preset `name` and `description` become keys; the API resolves them per current
   language; preset structure (`bindings`, key codes) is unchanged.
7. `runtime`: hold the current language, update it on settings change, pass it to message rendering;
   no restart required.

### Phase C — API and UI

8. `GET /api/settings`, `PUT /api/settings` (token-protected, JSON body `{"language": ...}`),
   `GET /locales/<lang>.json` (static, CSP-compatible), `capabilities.languages` advertises
   available locales.
9. Rewrite `web/i18n.mjs`: fetch the catalog for the current language, translate `data-i18n`
   attributes and key lookups, expose `t()` to `app.js`/`editors.mjs`; remove `localStorage`.
10. `app.js`: settings panel language selector (ru/en/zh), apply immediately, keep the draft, show
    daemon messages already localized by the server.

### Phase D — Documentation

11. Replace `README.md`, `docs/advanced-setup.md`, `docs/auto-follow.md`, `docs/fcitx5-vinput.md`
    with Russian content, keeping filenames, commands and image paths; remove Chinese-only text.
12. Update cross-references (README links, `packaging` desktop names if they reference docs).

### Phase E — Packaging and tests

13. `scripts/build-deb.sh`: copy `locales/` to `/usr/lib/vibetool/locales`; ensure `vibetool/i18n.py`
    resolves them from the installed location.
14. Tests: catalog parity across zh/en/ru, no-CJK scan of `vibetool/*.py` and `web/*.mjs` user-facing
    strings, plural forms (1, 2, 5, 21), fallback chain, settings atomic write and API, language
    switch affecting daemon messages, preset labels resolving in all locales.
15. Update existing tests that assert Chinese preset labels or Chinese error text.

## Complexity Tracking

| Item | Why | Mitigation |
|------|-----|-----------|
| ~586 UI literals to migrate | Keys must be stable and meaningful | Mechanical extraction with a script; parity test fails on any missing key |
| Chinese-as-key → ASCII keys | The current dictionary keys are Chinese sentences | One-time rename; `zh.json` values preserve exact current text so the Chinese UI does not change |
| Daemon renders text (not the page) | The setting governs daemon messages too | Language is a runtime field; server-side rendering keeps SSE payloads plain text |
| Russian plurals without ICU | Principle I forbids libraries | `plural_ru()` with the standard one/few/many rules plus a test table |
| Docs replaced in place | User decision B | Note the upstream-merge cost in the spec assumptions; keep filenames so links survive |

No constitution violations. No `NEEDS CLARIFICATION` items remain: all four open questions were
resolved during clarification.
