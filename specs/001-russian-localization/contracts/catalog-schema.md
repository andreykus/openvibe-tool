# Contract: Message Catalog

**Feature**: `specs/001-russian-localization/` | **Date**: 2026-12-02
**File**: `locales/<lang>.json` — one file per locale, read by `vibetool/i18n.py` and fetched by the
browser from `GET /locales/<lang>.json`.

## Shape

A flat JSON object, UTF-8, no comments, no nesting:

```json
{
  "ui.workspace.title": "键位工作台",
  "ui.action.shortcut": "快捷键",
  "msg.lighting.pending": "已发送，等待设备回读…",
  "msg.text.copied_one": "Текст скопирован ({count} фрагмент)",
  "msg.text.copied_few": "Текст скопирован ({count} фрагмента)",
  "msg.text.copied_many": "Текст скопировано ({count} фрагментов)",
  "preset.codex.name": "Codex CLI"
}
```

## Key grammar

```text
key      = prefix "." segment *( "." segment )
prefix   = "ui" | "msg" | "err" | "preset" | "doc"
segment  = lower *( lower | digit | "_" )
lower    = "a".."z"
```

- Maximum length 80 characters.
- Keys are stable: changing wording never changes a key.
- A key MUST exist in `zh` and `en`. A key used by any source file MUST exist in `ru` (parity test).
- Plural variants are additional keys, never nested objects:
  `<base>_one`, `<base>_few`, `<base>_many`, `<base>_other`.
- Reserved: keys starting with `test.` are ignored by parity checks (fixtures only).

## Value rules

| Rule | Detail |
|------|--------|
| Encoding | UTF-8, no BOM |
| Placeholders | `{name}` where `name` matches `^[a-z][a-z0-9_]*$`; every placeholder used in one locale MUST appear in the other locales for the same key |
| Escapes | no HTML; the browser sets `textContent`, never `innerHTML` |
| Length | ≤ 2000 characters per value |
| Whitespace | no leading/trailing whitespace; single spaces inside |
| Technical terms | `profile`, `layer`, `gesture`, `binding`, `knob`, `hold`, `double press`, `preview`, `follow` stay in English in all locales (spec FR-012) |
| Identifiers | shortcut strings, `/dev/uinput`, `RIGHTALT`, env var names, paths, profile ids are never inside translatable values unless quoted as `{param}` |

## Lookup and fallback

```text
t(key, **params):
  value = catalog[current][key] ?? catalog["en"][key] ?? key
  replace {name} with params[name]; leave unknown placeholders and log the key
```

`plural(key, n)`: pick `_one`/`_few`/`_many` by Russian rules (see `data-model.md`), then fall back to
the base key, then to English, then to the key string.

Language resolution order: request value → `settings.json` → system locale → `ru`.

## Categories and where they are used

| Prefix | Emitted by | Displayed in |
|--------|-----------|--------------|
| `ui.*` | browser only | labels, buttons, tabs, hints, table headers, empty states |
| `msg.*` | daemon (`server.py`, `runtime.py`, `voice.py`, `follow.py`, `cli_terminal.py`) | notices and status lines over SSE/HTTP |
| `err.*` | daemon and browser validation | error notices and 400 responses |
| `preset.*` | `presets.py` resolved by the API | preset cards and key labels |
| `doc.*` | reserved | future shared documentation strings |

## Guarantees enforced by tests

1. **Parity**: `zh` and `en` have identical key sets; `ru` contains every key present in either.
2. **Placeholders**: for a given key, the set of placeholders is identical across locales.
3. **No leftovers**: `vibetool/*.py` and `web/*.mjs` contain no CJK characters in user-facing string
   literals (allowlist: tests, comments, docstrings).
4. **Key usage**: every key referenced from source exists in all catalogs; every catalog key is
   referenced from source (orphans reported, not fatal).
5. **Determinism**: loading the same files twice yields identical objects (no merge order surprises).

## Packaging contract

- Development: catalogs read from `<repo>/locales`.
- Installed: catalogs at `/usr/lib/vibetool/locales`, resolved relative to `vibetool/__init__.py`'s
  parent-of-parent, so the same code works in both layouts.
- The `.deb` MUST fail the build if `locales/` is missing (guarded copy step).
