# Quickstart: Russian Localization

**Feature**: `specs/001-russian-localization/` | **Date**: 2026-12-02

Validation guide for the localization work. Contracts live in
[`contracts/i18n-api.md`](contracts/i18n-api.md) and
[`contracts/catalog-schema.md`](contracts/catalog-schema.md); entities in
[`data-model.md`](data-model.md); behavior in [`spec.md`](spec.md).

## Prerequisites

- Python 3.8+ and Node 22 (for the web tests)
- The repository checked out; no installation required
- Optional: a real AU05 for the device-message scenarios (everything below works in simulation)

## 1. Start the daemon in simulation

```sh
cd <repo>
/usr/bin/python3 -m vibetool --simulate --port 8765
```

Expected: banner prints the URL with `(simulation)`; no `/dev/uinput` access is required.

## 2. Catalog integrity

```sh
/usr/bin/python3 -m unittest tests.test_i18n -v
```

Expected: parity across `zh`/`en`/`ru` passes, placeholder sets match, the no-CJK scan reports zero
hits in user-facing literals, and the plural table (1, 2, 5, 11, 21, 22, 25) matches
`data-model.md`.

## 3. Language setting

```sh
curl -s localhost:8765/api/settings | python3 -m json.tool
curl -s -X PUT localhost:8765/api/settings \
  -H "Content-Type: application/json" \
  -H "X-VibeTool-Token: $(curl -s localhost:8765/api/state | python3 -c 'import json,sys;print(json.load(sys.stdin)["token"])')" \
  -d '{"language":"ru"}' | python3 -m json.tool
```

Expected: `available` lists `zh`, `en`, `ru`; `PUT` returns `{"ok": true, "language": "ru"}`; a
second `GET` reports `source: "settings"`.

Then confirm the deck configuration was not touched:

```sh
stat -c '%y %s' ~/.config/vibetool/config.json   # before and after PUT: unchanged
```

## 4. Russian interface

Open `http://127.0.0.1:8765` in a browser and walk the four core tasks from
`spec.md` (Story 1): change a binding, save, apply a preset, start and confirm voice input.

Expected: every label, hint, validation message and empty state is Russian; the product terms
`profile`, `layer`, `gesture`, `binding`, `knob`, `hold`, `double press`, `preview`, `follow` appear
in English; no Chinese or English sentences remain.

## 5. Daemon messages follow the setting

With the page open, trigger messages that originate in the daemon:

1. Open the follow panel in a non-X11 session → availability reason in Russian.
2. Apply lighting without a device → refusal in Russian.
3. Run `--simulate`, press a control, watch the notice stream → notices in Russian.
4. Switch the language to `en` in settings, repeat step 3 → the next notices are English, without
   restarting the daemon.

Expected: `spec.md` FR-003 and SC-009 hold; no message stays Chinese in Russian mode.

## 6. Fallback behavior

Temporarily remove one key from `locales/ru.json` (a copy, not the tracked file) and reload the page.

Expected: that label falls back to English, never to a raw key or an empty element; the parity test
fails, which is the intended signal.

## 7. Presets

```sh
curl -s localhost:8765/api/presets | python3 -m json.tool | head -20
```

Expected: names/descriptions are resolved in the current language; `bindings` and key strings are
identical to before localization (compare with `presets.py` keys, not labels).

## 8. Documentation

```sh
grep -rlP '[\x{4e00}-\x{9fff}]' README.md docs/*.md || echo "no Chinese docs left"
```

Expected: `no Chinese docs left`; `README.md` install steps reference files that exist in the
repository.

## 9. Existing gates still pass

```sh
/usr/bin/python3 -m unittest discover -s tests
node --test tests/model.test.mjs tests/i18n.test.mjs
node --check web/app.js && for f in web/*.mjs; do node --check "$f"; done
sh scripts/build-deb.sh && dpkg-deb -c dist/vibetool_*_all.deb | grep locales/
```

Expected: all tests pass, and the package contains `usr/lib/vibetool/locales/{zh,en,ru}.json`.

## Troubleshooting

| Symptom | Likely cause |
|---------|--------------|
| Labels show raw keys | catalog missing the key or the language was not applied |
| Chinese text appears in the Russian UI | literal not migrated; run the no-CJK scan to locate it |
| Language reverts after restart | `settings.json` not written (permissions) — check `err.settings.write` |
| Daemon messages stay English | the runtime kept the previous language; verify `/api/settings` `source` |

## Recorded gate run (2026-12-02)

Executed during `/speckit.implement` on this machine:

| Gate | Command | Result |
|------|---------|--------|
| Python | `python3 -m unittest discover -s tests` | 119 tests, OK |
| Web model | `node --test tests/model.test.mjs` | 13 tests, pass |
| Syntax | `node --check web/app.js web/*.mjs` | OK |
| Package | `sh scripts/build-deb.sh` | built, contains `usr/lib/vibetool/locales/{zh,en,ru}.json` |
| Locale parity | `python3 -m unittest tests.test_i18n` | 17 tests, OK |
| Live API | `PUT /api/settings {"language":"ru"}` then `GET /api/presets` | Russian preset names/descriptions |

Not yet covered: browser-side draft preservation (needs a real browser), Russian layout review at the
default width, native-speaker wording review.

## Russian layout check (automated)

`node tests/i18n-layout.mjs` runs the real page against a simulated daemon with Russian selected and
asserts: `document.documentElement.lang === "ru"`, no horizontal overflow at widths 1450/1280/1000/760/
600/430/390/340, no Chinese characters on the workspace, voice and settings pages, and Russian text in
the navigation. Result on 2026-12-02: **russian layout ok**.

## Draft preservation check (automated, real browser)

`node tests/i18n-layout.mjs` additionally: assigns `A` to the top/single binding, switches the
language to English through the settings picker, asserts the binding text is unchanged and the dirty
state is still shown (now in English), then switches back to Russian and asserts the draft again.
Result on 2026-12-02: **russian layout ok** (draft survives both switches).
