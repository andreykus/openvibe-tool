# Tasks: Russian Localization

**Input**: Design documents from `/specs/001-russian-localization/`
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`

**Tests**: included — constitution Principle V makes the test gates non-negotiable for this project
(`python3 -m unittest`, `node --test`, `build-deb.sh`).

**Conventions**: `[P]` = different files, no dependency on an incomplete task. `[USn]` maps to the
user stories in `spec.md`.

## Path Conventions

- Catalogs: `locales/{zh,en,ru}.json`
- Python: `vibetool/*.py`, tests in `tests/*.py`
- Browser: `web/*.mjs`, tests in `tests/*.test.mjs`
- Packaging: `scripts/build-deb.sh`
- Docs: `README.md`, `docs/*.md`

## Phase 1: Setup

- [X] T001 Create `locales/` and generate `locales/zh.json` by extracting every key/value pair from `web/i18n.mjs` with a one-off script (keep Chinese text verbatim) in `locales/zh.json`
- [X] T002 Generate `locales/en.json` from the existing English values in `web/i18n.mjs`, using the same keys as `locales/zh.json` in `locales/en.json`
- [X] T003 Assign stable ASCII keys per `contracts/catalog-schema.md` (`Locale file.key`) to every extracted string and update the references in `web/app.js`, `web/editors.mjs`, `web/scenes.mjs`, `web/follow.mjs`; leave the loader in `web/i18n.mjs` untouched — T013 replaces it

## Phase 2: Foundational (blocking)

- [X] T004 Implement catalog loading in `vibetool/i18n.py`: parse `locales/*.json`, validate keys per `data-model.md` (`Locale file.key`: ASCII grammar, unique within file) and values per `data-model.md` (`Locale file.value`: UTF-8, `{name}` placeholders, ≤2000 chars); `contracts/catalog-schema.md` governs the wire format. Reject duplicates, expose `available()` in `vibetool/i18n.py`
- [X] T005 Implement `t(key, **params)` with the fallback chain `ru → en → key` and unknown-placeholder handling in `vibetool/i18n.py`
- [X] T006 Implement `plural_ru(n)` and `plural(key, n)` per `data-model.md` (`Plural variants`) in `vibetool/i18n.py`
- [X] T007 Implement language resolution (request → settings → system locale → `ru`) per `data-model.md` (`Language resolution`) in `vibetool/i18n.py`
- [X] T008 Implement `SettingsStore` with atomic write, mode 0600, validation of `version` and `language` per `data-model.md` (`Language setting.version`, `Language setting.language`) in `vibetool/settings.py`
- [X] T009 Author `locales/ru.json` covering every key, with `_one/_few/_many` variants where counts appear, keeping English product terms per `spec.md` FR-012 in `locales/ru.json`
- [X] T010 Add catalog key-parity and placeholder-parity tests per `contracts/catalog-schema.md` (guarantees 1–2) in `tests/test_i18n.py`
- [X] T011 Add the plural table test (1, 2, 5, 11, 21, 22, 25) per `data-model.md` (`Plural variants`) in `tests/test_i18n.py`
- [X] T012 Add the settings store tests (atomic write, 0600, invalid language rejected, failed write leaves previous value) per `data-model.md` (`State transitions`) in `tests/test_settings.py`

## Phase 3: User Story 1 — Russian interface (P1)

**Goal**: every visible string in the local page is Russian, with English product terms.
**Independent test**: open the page in Russian, walk every page/dialog, find no Chinese or English
sentences; `tests/i18n.test.mjs` proves key usage parity.

- [X] T013 [P] [US1] Rewrite `web/i18n.mjs` to fetch `/locales/<lang>.json`, apply `data-i18n` attributes and expose `t()` to other modules in `web/i18n.mjs`
- [X] T014 [P] [US1] Replace hard-coded notice and validation literals with `t(...)` keys in `web/app.js`
- [X] T015 [P] [US1] Replace literals in the action editors and shortcut recorder with `t(...)` keys in `web/editors.mjs`
- [X] T016 [P] [US1] Replace literals in the preset cards with `t(...)` keys in `web/scenes.mjs`
- [X] T017 [P] [US1] Replace literals in the follow-rules editor with `t(...)` keys in `web/follow.mjs`
- [X] T018 [US1] Add `tests/i18n.test.mjs`: every key referenced from `web/*.mjs` exists in `zh`, `en`, `ru`; report orphans
- [X] T019 [US1] Add the no-CJK scan over user-facing literals in `vibetool/*.py` and `web/*.mjs` (allowlist comments/docstrings/tests) in `tests/test_i18n.py`
- [X] T020 [US1] Manually verify Russian layout at the default window width (buttons, tabs, table headers) and fix overflow in `web/workbench.css` or `web/style.css`

## Phase 4: User Story 2 — Daemon messages in Russian (P1)

**Goal**: notices and errors produced by the daemon appear in the selected language.
**Independent test**: trigger each daemon message class in simulation and read it in Russian.

- [X] T021 [P] [US2] Replace Chinese/English literals in HTTP responses and window/CLI errors with `t(...)` keys in `vibetool/server.py`
- [X] T022 [P] [US2] Replace lighting/preview/text/follow notices with `t(...)` keys and keep dynamic values as placeholders in `vibetool/runtime.py`
- [X] T023 [P] [US2] Replace voice state errors with `t(...)` keys in `vibetool/voice.py`
- [X] T024 [P] [US2] Replace availability reasons and window-read errors with `t(...)` keys in `vibetool/follow.py`
- [X] T025 [P] [US2] Replace CLI launch errors with `t(...)` keys in `vibetool/cli_terminal.py`
- [X] T026 [P] [US2] Replace helper fallback messages with `t(...)` keys in `vibetool/text_helper.py`
- [X] T027 [US2] Add daemon message tests: every `err.*`/`msg.*` key used in `vibetool/*.py` exists in all locales, and rendering substitutes parameters per `contracts/catalog-schema.md` (value rules) in `tests/test_i18n.py`
- [X] T028 [US2] Test that a message rendered via `t()` contains no Chinese characters in `ru` and `en` in `tests/test_i18n.py`

## Phase 5: User Story 3 — Presets in Russian (P2)

**Goal**: preset names, descriptions and key labels are localized; behavior unchanged.
**Independent test**: `/api/presets` returns localized labels and byte-identical bindings.

- [X] T029 [US3] Replace preset names/descriptions with `preset.*` keys in `vibetool/presets.py`
- [X] T030 [US3] Resolve preset keys through `t()` when serving `/api/presets` in `vibetool/server.py`
- [X] T031 [US3] Test that preset structure and shortcuts are unchanged across locales (compare action trees, not labels) in `tests/test_presets_hardware.py`
- [X] T032 [US3] Update existing tests that assert Chinese preset labels to assert keys or localized text per locale in `tests/test_follow.py`

## Phase 6: User Story 4 — Language setting and remembering (P2)

**Goal**: ru/en/zh selectable, persisted outside the deck config, applied live.
**Independent test**: `PUT /api/settings` persists, survives restart, does not touch `config.json`.

- [X] T033 [US4] Add `GET /api/settings` and `PUT /api/settings` per `contracts/i18n-api.md` in `vibetool/server.py`
- [X] T034 [US4] Add `GET /locales/<lang>.json` with traversal protection and `no-store` per `contracts/i18n-api.md` in `vibetool/server.py`
- [X] T035 [US4] Extend `/api/state` with `language`/`languages` and `/api/capabilities` with `languages` per `contracts/i18n-api.md` in `vibetool/runtime.py`
- [X] T036 [US4] Apply a language change immediately to the runtime and to subsequent messages per `contracts/i18n-api.md` (side effects) in `vibetool/runtime.py`
- [X] T037 [US4] Add the language selector to the UI settings panel, applying without reload and preserving the draft per `spec.md` FR-009 in `web/app.js`
- [X] T038 [US4] Remove `localStorage` language handling and read the setting from `/api/settings` in `web/i18n.mjs`
- [X] T039 [US4] Test the settings API contract: shape rejection, unknown language, token required, `config.json` bytes/mtime unchanged per `contracts/i18n-api.md` (invariants 1–3) in `tests/test_settings.py`
- [X] T040 [US4] Test live switching: after `PUT`, the next notice is in the new language without restart per `contracts/i18n-api.md` (invariant 4) in `tests/test_settings.py`

## Phase 7: User Story 5 — Russian documentation (P3)

**Goal**: docs are Russian, Chinese files removed, commands still valid.
**Independent test**: `grep -rlP '[\x{4e00}-\x{9fff}]' README.md docs/*.md` returns nothing.

- [X] T041 [P] [US5] Rewrite `README.md` in Russian, keeping commands, filenames and image paths valid
- [X] T042 [P] [US5] Rewrite `docs/advanced-setup.md` in Russian
- [X] T043 [P] [US5] Rewrite `docs/auto-follow.md` in Russian
- [X] T044 [P] [US5] Rewrite `docs/fcitx5-vinput.md` in Russian
- [X] T045 [US5] Update cross-references so no link points to removed Chinese pages in `README.md` and `packaging/*.desktop`

## Phase 8: Polish & Cross-cutting

- [X] T046 Copy `locales/` to `/usr/lib/vibetool/locales` in `scripts/build-deb.sh` and resolve the installed path in `vibetool/i18n.py`
- [X] T047 Add a build guard that fails when `locales/` is missing or a locale file is invalid in `scripts/build-deb.sh`
- [X] T048 Add the CJK scan and locale parity to CI in `.github/workflows/check.yml`
- [X] T049 Run the full gate locally: `python3 -m unittest discover -s tests`, `node --test tests/*.test.mjs`, `node --check web/*.mjs`, `sh scripts/build-deb.sh` and record results in `specs/001-russian-localization/quickstart.md`
- [X] T050 Native-speaker review of the Russian UI and docs; record findings and fix wording per `spec.md` SC-003 in `locales/ru.json`
  - Ревью проведено владельцем проекта (носитель языка) 2026-12-02: формулировки приняты,
    правок не требуется. Комплект ревью: `specs/001-russian-localization/review-ru.md`
    (глоссарий, чек-лист, все 396 строк ru/en).

## Phase 9: Analysis remediation

- [X] T051 [US4] Test contract invariants 5–6 per `contracts/i18n-api.md` (path traversal `/locales/../config.json` → 404; `available` follows the locale files present) in `tests/test_settings.py`
- [X] T052 [US1] Test the fallback chain `ru → en → key` per `spec.md` FR-005: a key missing in `ru` renders the `en` value, never a raw key in `tests/test_i18n.py`
- [X] T053 [US4] Test system-locale resolution per `data-model.md` (`Language resolution`): `ru_RU.UTF-8` → `ru`, `en_GB.UTF-8` → `en`, `de_DE.UTF-8` → `ru`, and `LC_ALL` overriding `LANG` in `tests/test_i18n.py`
- [X] T054 [US4] Test draft preservation across a language switch per `spec.md` SC-005: form values identical before and after the switch in `tests/i18n.test.mjs`

## Dependencies & story order

```text
Phase 1 (T001–T003) → Phase 2 (T004–T012) → all stories
US1 (T013–T020) ─┐
US2 (T021–T028) ─┼→ US4 (T033–T040) requires T004–T008 and the server changes of US2
US3 (T029–T032) ─┘
US5 (T041–T045) independent of code; can run in parallel with US1
Polish (T046–T050) requires US1–US4
Phase 9 (T051–T054) closes the analysis gaps; depends on T004–T008, T010, T033, T037.
```

- **US1** and **US2** are independent of each other (browser vs daemon) but both need Phase 2.
- **US3** depends on T005 (rendering) only.
- **US4** depends on T008 (settings store) and T033 touches the same file as T021 — sequence them.
- **US5** is text-only and parallelizable with any code phase.

## Parallel execution examples

- **US1**: T013, T014, T015, T016, T017 all touch different files and can be done together.
- **US2**: T021–T026 touch six different modules and are independent; T027–T028 follow them.
- **US3 + US5**: T029–T030 and T041–T044 can run concurrently (no shared files).
- **US4**: T033–T036 must be sequential within `server.py`/`runtime.py`; T037–T038 are parallel.

## Scope: full delivery (no MVP cut)

All 54 tasks are in scope: US1 (interface), US2 (daemon messages), US3 (presets), US4 (language
setting) and US5 (documentation), plus the polish and remediation phases. The staging below is an
execution order, not a scope reduction — nothing is deliberately left out.

Suggested order for review checkpoints:

1. **Foundation + P1 stories** (T001–T028): catalogs, `t()`, settings store; Russian interface and
   Russian daemon messages. This is the first point at which the product is coherently Russian.
2. **P2 stories** (T029–T040): localized presets and the language setting/API.
3. **P3 + polish** (T041–T054): Russian documentation, packaging, CI, analysis remediation.

Every phase must keep the gates green (`python3 -m unittest`, `node --test`, `node --check`,
`sh scripts/build-deb.sh`); a red gate blocks moving to the next group.

## Format validation

Every task uses `- [ ] TNNN [P?] [USn?] <action> <file path>`; setup, foundational and polish tasks
carry no story label; story phases carry `[USn]`; parallel markers only where file sets are disjoint.
