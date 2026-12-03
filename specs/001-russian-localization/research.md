# Research: Russian Localization

**Feature**: `specs/001-russian-localization/` | **Date**: 2026-12-02

Findings from reading the codebase: how localization works today, what the constraints are, and the
decisions taken before design.

## Current state (evidence)

- `web/i18n.mjs` (191 lines) holds a single `english` map whose **keys are Chinese sentences**, plus
  a mutable `language` variable read from `localStorage` ("zh" or "en" only). `translateUI()`
  walks `[data-i18n]` elements and `setupLanguage()` applies the map.
- 586 quoted literals in `i18n.mjs` (≈290 translation pairs).
- `web/app.js`, `editors.mjs`, `scenes.mjs`, `follow.mjs` contain Chinese literals used directly as
  keys or as notices (for example `notice("已保存")`).
- Six Python modules emit Chinese user-facing text: `server.py`, `runtime.py`, `voice.py`,
  `follow.py`, `cli_terminal.py`, `presets.py` (plus fallback text in `text_helper.py`).
- `presets.py` hard-codes Chinese preset names/descriptions; `test_follow.py` asserts preset
  behavior, not labels.
- The config file is validated by `vibetool/config.py` and mirrored by `web/model.mjs`; the language
  must not enter that schema (constitution Principle III).
- Packaging copies `vibetool/*.py` and `web/*` only; no data directory exists yet.

## Decision 1 — Catalog location and format

**Decision**: `locales/{zh,en,ru}.json` at repo root, flat `key → string` objects, `{param}`
placeholders, no nesting, no comments.

**Rationale**: one file per locale matches the chosen i18n model; flat JSON is trivially loaded by
stdlib `json` on both sides; placeholders avoid string concatenation; shipping the same files to
`/usr/lib/vibetool/locales` keeps one source of truth after installation.

**Alternatives considered**: keep Chinese sentences as keys (rejected: cannot express ru cleanly,
guarantees drift, blocks keys that differ in meaning); gettext `.po` (rejected: needs compile step
and external tooling); YAML (rejected: adds parsing rules without benefit); per-component files
(rejected: three files are easier to parity-check).

## Decision 2 — Stable ASCII keys

**Decision**: keys look like `ui.workspace.title`, `msg.lighting.pending`, `preset.codex.name`,
`err.voice.backend`, grouped by surface, lowercase, dot-separated, ASCII only.

**Rationale**: keys must survive wording changes in any language; grouping by surface makes the
parity test readable; ASCII keys avoid encoding issues in diffs and tooling.

**Alternatives considered**: hashed keys (rejected: unreadable); numeric ids (rejected: merge
conflicts); English text as keys (rejected: the same problem as Chinese keys, just in another
language).

## Decision 3 — Where the language setting lives

**Decision**: `$XDG_CONFIG_HOME/vibetool/settings.json`, `{"language": "ru"}`; written atomically with
mode 0600 by a new `SettingsStore`, separate from `config.json`.

**Rationale**: the deck configuration is a hardware contract (Principle III) and must not grow UI
preferences; a separate file keeps migration paths independent; atomic write mirrors
`ConfigStore.save()`.

**Alternatives considered**: field inside `config.json` (rejected: touches the mirrored schema and
the device config); `localStorage` only (rejected by the clarification: the daemon needs the
language too); environment variable only (rejected: not persistent).

## Decision 4 — Language resolution order

**Decision**: `PUT /api/settings` value → `settings.json` → system locale (`LC_ALL`, `LC_MESSAGES`,
`LANG`, first two letters) → project default `ru`.

**Rationale**: matches the clarification (system language if supported, else Russian); reading three
env vars covers shells that set only one; truncating to the primary subtag handles `ru_RU.UTF-8`,
`en_GB.UTF-8`, `zh_CN.UTF-8`.

**Alternatives considered**: full locale matching with region (rejected: unnecessary for three
locales); browser `navigator.language` as the primary source (rejected: the daemon has no browser).

## Decision 5 — Who renders daemon messages

**Decision**: the daemon renders text from the catalog using its current language and sends plain
strings; the page displays them unchanged.

**Rationale**: the clarification requires one setting to govern both surfaces; server-side rendering
keeps the SSE and HTTP payloads as simple text (no key/param protocol change), and the message
catalog stays the only source of wording.

**Alternatives considered**: send keys + params, render in the browser (rejected: two renderers, and
messages that arrive while the page is closed would lose their language); send English and translate
client-side (rejected: English would leak into logs-free payloads and add a lookup layer).

**Trade-off accepted**: a client in a different language than the setting would show daemon text in
the setting's language. Because the setting is application-wide and the page always reads it, this
cannot happen in practice.

## Decision 6 — Russian plural forms without ICU

**Decision**: keys may define `_one`, `_few`, `_many`, `_other` variants; `plural_ru(n)` applies the
standard rules (n%10==1 && n%100!=11 → one; n%10 in 2..4 && n%100 not in 12..14 → few; else many),
and `plural(key, n)` picks the variant, falling back to the base key.

**Rationale**: Principle I forbids Babel/ICU; the rule set is small and testable with a fixed table
(1, 2, 5, 11, 21, 22, 25).

**Alternatives considered**: single form with a neutral phrasing (rejected: reads badly and fails
the "grammatically correct" requirement); a full CLDR implementation (rejected: overkill for one
language).

## Decision 7 — Fallback chain

**Decision**: missing key in `ru` → `en` → key string, with the key shown in the UI only as a last
resort; a test asserts that no key used by code is missing from `zh` and `en`.

**Rationale**: a visible key is a bug signal, not a crash; English is the safest fallback for a
Russian user; `zh` is the source language and must never be missing.

**Alternatives considered**: fallback to `zh` (rejected: unreadable for the target user); throw at
startup (rejected: a missing label must not stop the driver).

## Decision 8 — Presets

**Decision**: `presets.py` returns keys (`preset.workbuddy.default.name`), and the API resolves them
through the current language; the preset body (bindings, shortcuts) is unchanged.

**Rationale**: keeps wording in the catalog; preset tests that assert behavior stay valid.

**Alternatives considered**: keep Chinese labels and translate only the UI (rejected: preset cards
are the first thing a user sees); duplicate preset metadata per language in Python (rejected:
divergence).

## Decision 9 — Documentation replacement

**Decision**: overwrite `README.md` and `docs/*.md` with Russian content, keeping filenames, commands
and image paths; delete Chinese-only pages rather than leaving them orphaned.

**Rationale**: user decision B; keeping filenames preserves existing links (including from
`packaging/*.desktop` and the built `.deb` docs).

**Alternatives considered**: `README.ru.md` alongside (rejected by the user); a `docs/ru/` subtree
(rejected: same reason); machine translation of the Chinese originals (rejected: terminology drift).

**Maintenance cost**: upstream ships Chinese docs; merges will conflict. Resolution policy is
recorded in the spec assumptions.

## Decision 10 — Verification strategy

**Decision**: five automated checks plus one manual walkthrough:

1. **Parity**: keys used by code exist in `zh`, `en`, `ru`; no duplicate keys.
2. **No-CJK scan**: `vibetool/*.py` and `web/*.mjs` contain no CJK literals in user-facing strings
   (allowlist for tests and docs).
3. **Plural table**: `plural_ru` on 1/2/5/11/21/22/25.
4. **Settings**: atomic write, 0600, survives reload, invalid values rejected.
5. **Live switch**: changing the language changes the next daemon message without restart.
6. **Manual**: Russian walkthrough of the four core tasks plus the docs README.

**Rationale**: the first two catch the failure modes that matter (missing or forgotten strings); the
rest cover behavior. Automated where possible, manual only for wording quality.

**Alternatives considered**: screenshot diffing (rejected: no visual baseline exists); full UI e2e in
CI (deferred: the browser smoke test is not wired yet).
