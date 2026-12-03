# Data Model: Russian Localization

**Feature**: `specs/001-russian-localization/` | **Date**: 2026-12-02

## Entities

### Locale file

One JSON object per language, at `locales/<lang>.json`.

| Field | Type | Rules |
|-------|------|-------|
| key | string | ASCII, `^[a-z][a-z0-9]*(\.[a-z][a-z0-9_]*)+$`, unique within a file, stable across languages |
| value | string | UTF-8; may contain `{name}` placeholders; no leading/trailing whitespace; max 2000 chars |
| plural variants | string keys | suffixes `_one`, `_few`, `_many`, `_other` on a base key; at least `_one`/`_few`/`_many` for counts shown to users |

Locales: `zh` (source language), `en`, `ru` (project language). A key MUST exist in `zh` and `en`;
`ru` MUST exist for every key used by code (parity test).

**Key namespace** (prefix → surface):

| Prefix | Surface | Example |
|--------|---------|---------|
| `ui.` | browser labels, buttons, hints, table headers | `ui.workspace.title` |
| `msg.` | notices and errors the daemon emits | `msg.lighting.pending` |
| `err.` | failures with a cause (validation, device, voice) | `err.voice.backend` |
| `preset.` | preset names, descriptions, key labels | `preset.codex.name` |
| `doc.` | reserved for documentation strings shared with the app | `doc.follow.x11_only` |

### Language setting

`$XDG_CONFIG_HOME/vibetool/settings.json` (mode 0600, atomic replace).

```json
{
  "version": 1,
  "language": "ru"
}
```

| Field | Type | Rules |
|-------|------|-------|
| version | integer | currently `1`; unknown versions are rejected |
| language | enum | one of the locales present in `locales/`; default from system locale, else `ru` |

Validation: unknown keys are rejected (same discipline as the deck config); the file is never
rewritten on a failed read — the in-memory default (system-resolved language) is used and the error
is surfaced as a message key, not a crash.

### Language resolution

| Order | Source | Example |
|-------|--------|---------|
| 1 | `PUT /api/settings` value | `"ru"` |
| 2 | `settings.json` | `{"language": "en"}` |
| 3 | `LC_ALL`, `LC_MESSAGES`, `LANG` (first two letters) | `ru_RU.UTF-8` → `ru` |
| 4 | project default | `ru` |

A resolved value that is not an available locale falls through to the next step.

### Plural variants

For a count `n`, `plural_ru(n)`:

| Condition | Variant |
|-----------|---------|
| n % 10 == 1 and n % 100 != 11 | `_one` |
| n % 10 in 2..4 and n % 100 not in 12..14 | `_few` |
| otherwise | `_many` |

Lookup: `plural(key, n)` tries `<key>_one|_few|_many`, then the base key, then the English variant,
then the key string.

### Message rendering

A rendered daemon message is `t(key, **params)`:

- key resolved in the current language;
- `{param}` replaced by the supplied value (`str()` of ints/floats, no locale-specific number
  formatting in this iteration);
- unknown placeholder → message is emitted with the placeholder left intact and an `error`-level log
  entry naming the key and the parameter.

## State transitions

**Language**: `resolved` → `applied` (in-memory) → `persisted` (`settings.json` written) — all three
happen on `PUT /api/settings`; failure to persist leaves the previous persisted value and reports an
error, but the in-memory language stays unchanged (no half-applied state).

**Catalog load**: `absent` → `loaded` (once per process) → `reloaded` (not supported in this
iteration; a restart is required if files change on disk).

## Relationships

```text
locales/<lang>.json 1 ─── * key
key 1 ─── 0..3 plural variants
settings.json 1 ─── 1 language
language 1 ─── * rendered message
preset metadata * ─── 1 preset.* key
```

## Constraints traced to requirements

| Constraint | Requirement |
|-----------|-------------|
| Every key used by code exists in all three locales | FR-001, FR-005, SC-001 |
| No CJK literals in user-facing code | FR-002, FR-003, SC-002 |
| English product terms unchanged | FR-006, FR-012, SC-011 |
| Language persists outside `config.json` | FR-008, SC-009 |
| Switching keeps drafts | FR-009, SC-005 |
| Dynamic values preserved | FR-007 |
| Documentation replaced, no Chinese left | FR-011, SC-008 |
| Locales discovered from files | FR-013 |
