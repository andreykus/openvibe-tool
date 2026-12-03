# Contract: OpenCode Integration Surface

**Feature**: `specs/002-opencode-preset/` | **Date**: 2026-12-03

## 1. `POST /api/profile`

Requires `X-VibeTool-Token` (same check as every write). Body is a JSON object with `id` and optional
`layer`.

**Request**

```json
{ "id": "opencode-desktop", "layer": 0 }
```

**200**

```json
{ "ok": true, "profile": "opencode-desktop" }
```

| Rule | Behaviour |
|------|-----------|
| Unknown id | `400`, message states the profile is unknown |
| Missing/non-string `id` | `400` |
| `layer` outside 0–3 | `400` from the config validator |
| No daemon listening | the caller treats it as best effort |

**Side effects**: gestures and overlays reset, follow selection cleared, active profile/layer changed
in memory, `state_changed` published. `config.json` is not written; a restart returns to the saved
profile.

## 2. `GET /api/presets`

Each OpenCode entry resolves its name and description into the active language:

```json
{
  "opencode": {
    "description": "Голос · Отправка · Палитра команд (CLI и десктоп)",
    "profile": {
      "name": "OpenCode CLI",
      "layers": [
        {
          "name": "Основной layer",
          "bindings": {
            "top":    { "single": { "type": "shortcut", "keys": "RIGHTALT", "mode": "hold", "label": "Голосовой ввод" } },
            "middle": { "single": { "type": "shortcut", "keys": "ENTER", "label": "Отправить / подтвердить" } },
            "bottom": { "single": { "type": "shortcut", "keys": "ESC", "label": "Прервать / отменить" } },
            "knob":   { "single": { "type": "shortcut", "keys": "CTRL+P", "label": "Палитра команд" } },
            "ccw":    { "single": { "type": "macro", "label": "Новый диалог",
                                    "steps": [ { "type": "shortcut", "keys": "CTRL+X" },
                                               { "delay_ms": 60 },
                                               { "type": "shortcut", "keys": "N" } ] } },
            "cw":     { "single": { "type": "macro", "label": "Сжать сессию",
                                    "steps": [ { "type": "shortcut", "keys": "CTRL+X" },
                                               { "delay_ms": 60 },
                                               { "type": "shortcut", "keys": "C" } ] } }
          }
        }
      ]
    }
  }
}
```

`opencode-desktop` has the same bindings and its own name/description keys.

## 3. Launcher CLI

| Command | Behaviour |
|---------|-----------|
| `vibetool-opencode [args…]` | activates profile `opencode`, opens GNOME Terminal with `--role=vibetool-opencode`, runs `opencode` |
| `vibetool-opencode-desktop [args…]` | activates profile `opencode-desktop`, runs `/opt/OpenCode/ai.opencode` (or `ai.opencode` from `PATH`) |

| Failure | Result |
|---------|--------|
| `opencode` binary missing | localized error, exit 1, no terminal opened |
| GNOME Terminal missing | localized error, exit 1 |
| Desktop binary missing | localized error, exit 1 |
| Daemon not running | launch proceeds; activation silently skipped |

Argument passing: everything after the command is forwarded verbatim; the working directory stays the
caller's directory.

## 4. Desktop entries

| File | Name | Exec |
|------|------|------|
| `vibetool-opencode.desktop` | OpenCode (VibeTool) | `/usr/bin/vibetool-opencode` |
| `vibetool-opencode-desktop.desktop` | OpenCode Desktop (VibeTool) | `/usr/bin/vibetool-opencode-desktop` |

## 5. Follow rules (created by “add CLI follow”)

| id | matcher | profile |
|----|---------|---------|
| `follow-opencode` | role `vibetool-opencode` | `opencode` |
| `follow-opencode-desktop` | WM class `ai.opencode.desktop` | `opencode-desktop` |

Second run: no duplicate ids, existing profiles untouched, total rules unchanged.

## Invariants (tested)

1. Presets validate against the config schema (`test_presets_hardware`).
2. Both launchers activate their profile (`test_follow.ProfileActivationTests`).
3. Unknown profile id is rejected and the file is unchanged (`test_runtime_api`).
4. Both profiles appear in the catalog and the CLI-follow setup adds no duplicates (browser flow).
