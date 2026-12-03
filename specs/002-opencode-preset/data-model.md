# Data Model: OpenCode Preset

**Feature**: `specs/002-opencode-preset/` | **Date**: 2026-12-03

## Entities

### Preset entry (catalog)

Returned by `GET /api/presets`; the API resolves `preset.*` keys into the active language.

| Field | Type | Rules |
|-------|------|-------|
| id | string | `opencode`, `opencode-desktop` (ASCII, stable) |
| description | string | resolved from `preset.<id>.description` |
| profile.name | string | resolved from `preset.<id>.name` |
| profile.layers | array | exactly four layers (schema requirement) |
| bindings.top / middle / bottom / knob / cw / ccw | action | one action per control, gesture `single` |

### Bindings (both profiles)

| Control | Action |
|---------|--------|
| top | `shortcut` `RIGHTALT`, `mode: hold`, label `preset.label.voice` |
| middle | `shortcut` `ENTER`, label `preset.label.confirm` |
| bottom | `shortcut` `ESC`, label `preset.label.cancel` |
| knob | `shortcut` `CTRL+P`, label `preset.label.command_palette` |
| ccw | `macro` [`CTRL+X`, 60 ms, `N`], label `preset.label.new_session` |
| cw | `macro` [`CTRL+X`, 60 ms, `C`], label `preset.label.compact` |

Layers 1–3 contain `inherit` bindings, matching the other CLI presets.

### Tool mapping (launcher contract)

| Tool id | Profile activated | Window identity |
|---------|-------------------|-----------------|
| `codex` | `codex-cli` | role `vibetool-codex` |
| `claude` | `claude-code` | role `vibetool-claude` |
| `opencode` | `opencode` | role `vibetool-opencode` |
| `opencode-desktop` | `opencode-desktop` | WM class `ai.opencode.desktop` |

### Follow rule

Existing schema; two entries are created for OpenCode:

| Field | Terminal rule | Desktop rule |
|-------|---------------|--------------|
| id | `follow-opencode` | `follow-opencode-desktop` |
| name | `OpenCode` | `OpenCode Desktop` |
| role | `vibetool-opencode` | `""` |
| wm_class | `""` | `ai.opencode.desktop` |
| profile | `opencode` | `opencode-desktop` |
| layer | `0` | `0` |

A rule requires at least one of class/title/role; both satisfy that. Rules are matched first-wins.

### Runtime selection

`POST /api/profile` sets `active_profile`/`active_layer` in memory:

```text
saved profile (config.json)  ──launch──▶  session selection (memory)  ──restart──▶  saved profile
```

The follow feature may override the session selection while enabled; disabling follow returns to the
saved profile.

## Validation rules

- Preset ids must exist in `config.profiles` before a rule can reference them (config validator).
- `POST /api/profile` rejects unknown ids with `400` and does not mutate the file.
- Rotation bindings accept a single action; macros are allowed there, held actions are not.
- Profile and rule count limits (32 / 64) include the two OpenCode entries.

## State transitions

| Start | Event | End |
|-------|-------|-----|
| saved profile | launcher activates OpenCode | session profile `opencode` |
| session profile | launcher activates desktop | session profile `opencode-desktop` |
| session profile | follow matches a window | follow selection (profile, layer) |
| session profile | daemon restart | saved profile |
| any | `POST /api/profile` unknown id | unchanged, `400` |
