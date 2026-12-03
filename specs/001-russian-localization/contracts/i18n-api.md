# Contract: Localization HTTP API

**Feature**: `specs/001-russian-localization/` | **Date**: 2026-12-02
**Consumers**: the local browser UI only (loopback, same origin)

All endpoints inherit the existing server security: loopback bind, `Host`/`Origin` checks,
`Sec-Fetch-Site` refusal, strict JSON bodies (≤1 MiB, 5 s timeout) and the `X-VibeTool-Token` header
for writes. Responses stay `no-store`.

## GET `/api/settings`

Returns the effective settings and the languages available from the catalog files.

**200**

```json
{
  "language": "ru",
  "available": ["zh", "en", "ru"],
  "source": "settings"
}
```

| Field | Type | Meaning |
|-------|------|---------|
| `language` | string | effective language after resolution |
| `available` | string[] | locales detected from `locales/*.json`, sorted |
| `source` | enum | `settings` \| `system` \| `default` — where the value came from |

**Errors**: `500` only if the catalog directory is unreadable (message key `err.i18n.catalog`).

## PUT `/api/settings`

Requires `X-VibeTool-Token`. Replaces the language setting.

**Request**

```json
{ "language": "en" }
```

| Rule | Behavior |
|------|----------|
| Body is a JSON object with exactly `language` | otherwise `400` `err.settings.shape` |
| `language` is one of `available` | otherwise `400` `err.settings.unknown_language` |
| Writable settings directory | otherwise `500` `err.settings.write` (in-memory value unchanged) |

**200**

```json
{ "ok": true, "language": "en", "available": ["zh", "en", "ru"] }
```

**Side effects**: the runtime's current language changes immediately; subsequent daemon messages and
`/api/state` payloads use it. The deck configuration file is not touched (asserted by a test that
compares the file bytes and mtime before/after).

## GET `/locales/<lang>.json`

Static catalog for the browser.

| Rule | Behavior |
|------|----------|
| `<lang>` is one of the available locales | `200 application/json`, `Cache-Control: no-store` |
| Unknown or traversal-like path (`..`, absolute) | `404` |
| Non-UTF-8 or unparsable JSON on disk | `500 err.i18n.catalog` |

The response is the catalog object exactly as stored; the browser must not mutate it.

## GET `/api/state` (extended)

Existing payload gains:

```json
{ "language": "ru", "languages": ["zh", "en", "ru"] }
```

No other field changes. The token field is unchanged.

## GET `/api/capabilities` (extended)

```json
{ "languages": { "available": ["zh", "en", "ru"], "current": "ru" } }
```

## SSE `/api/events` (contract unchanged)

`notice` and `error` events keep carrying a single plain `message` string. The daemon renders it in
the current language **before** publishing; the browser displays it verbatim. No `key`/`params`
fields are added — this is the deliberate choice from research Decision 5.

## Error message convention

Every `error`/`notice` string produced by the server after this feature comes from the catalog. API
error responses carry the rendered text in `error`, as today; clients keep displaying it directly.

## Invariants (tested)

1. `PUT` with a body containing extra fields is rejected.
2. `PUT` without the token is rejected (existing `_secure(write=True)` path).
3. `PUT` does not modify `config.json` (bytes and mtime unchanged).
4. After `PUT`, the next `/api/events` `notice` is in the new language without a daemon restart.
5. `/locales/../config.json` returns `404`.
6. `available` reflects the files present; removing a file removes the language from both endpoints.
