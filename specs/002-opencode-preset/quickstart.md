# Quickstart: OpenCode Preset

**Feature**: `specs/002-opencode-preset/` | **Date**: 2026-12-03

Validation guide for both OpenCode surfaces. Contracts are in
[`contracts/opencode-integration.md`](contracts/opencode-integration.md); entities in
[`data-model.md`](data-model.md).

## Prerequisites

- Daemon installed and running (`systemctl --user status vibetool`), or a source checkout
- `opencode` on `PATH` for the terminal profile
- The desktop app at `/opt/OpenCode/ai.opencode` (or `ai.opencode` in `PATH`)
- `xprop`/`wmctrl` only if you want to test automatic switching (X11)

## 1. Catalog contains both profiles

```sh
curl -s localhost:8765/api/presets | python3 -c '
import json,sys
d=json.load(sys.stdin)
for pid in ("opencode","opencode-desktop"):
    b=d[pid]["profile"]["layers"][0]["bindings"]
    print(pid, d[pid]["profile"]["name"])
    print("  top:", b["top"]["single"]["keys"], b["top"]["single"].get("mode"))
    print("  rotation:", [s.get("keys") for s in b["ccw"]["single"]["steps"]])
'
```

Expected: both ids, `RIGHTALT` with `mode: hold`, rotation macros starting with `CTRL+X`.

## 2. Profile switching through the API

```sh
TOKEN=$(curl -s localhost:8765/api/state | python3 -c 'import json,sys;print(json.load(sys.stdin)["token"])')
curl -s -X POST localhost:8765/api/profile \
  -H "Content-Type: application/json" -H "X-VibeTool-Token: $TOKEN" \
  -d '{"id":"opencode-desktop"}'
curl -s localhost:8765/api/state | python3 -c 'import json,sys;print(json.load(sys.stdin)["active_profile"])'
```

Expected: `{"ok": true, "profile": "opencode-desktop"}` and the state reports that profile. After a
daemon restart the saved profile returns (the file was not modified).

## 3. Launchers

```sh
vibetool-opencode            # terminal, profile opencode
vibetool-opencode-desktop    # app, profile opencode-desktop
```

Expected: the terminal opens with role `vibetool-opencode`; the desktop app opens; the active profile
in `/api/state` matches the launcher. With the daemon stopped, both still launch the tool.

## 4. Keys in the running app

With the OpenCode terminal focused:

| Action | Expected result |
|--------|-----------------|
| hold top key, speak, release | text is transcribed and inserted (voice setup required) |
| middle key | message submitted (Enter) |
| bottom key | generation interrupted (Esc) |
| knob press | command palette (Ctrl+P) |
| knob clockwise | session compacted (Ctrl+X, C) |
| knob counter-clockwise | new session (Ctrl+X, N) |

If `leader` was remapped in `~/.config/opencode/cli.json`, adjust the two rotation macros
accordingly.

With the desktop app focused, the profile uses the app's own keybinds (there is no TUI leader):

| Action | Expected result |
|--------|-----------------|
| knob press | new tab/session (Ctrl+N) |
| knob counter-clockwise | previous session (Alt+Up) |
| knob clockwise | next session (Alt+Down) |
| hold bottom key | current session compacted (helper, POST /api/session/<newest>/compact) |

## 5. Automatic switching (X11 only)

1. Settings → «Настроить follow для CLI», save.
2. Focus the OpenCode terminal → profile `opencode`.
3. Focus the desktop app → profile `opencode-desktop`.
4. Focus another window → default profile.

On Wayland the follow panel reports the feature as unavailable; the preset itself still works.

## 6. Gates

```sh
ruff check .
python3 -m unittest discover -s tests
node --test tests/model.test.mjs tests/i18n.test.mjs
sh scripts/build-deb.sh
```

Expected: all pass; the `.deb` contains `vibetool-opencode`, `vibetool-opencode-desktop` and their
desktop entries.

## Troubleshooting

| Symptom | Likely cause |
|---------|--------------|
| Knob does nothing | focus is not in OpenCode, or `leader` is remapped |
| Two sessions open at once | the knob emitted two detents; reduce rotation speed |
| Profile does not switch on launch | daemon not running, or the API token request failed |
| Desktop launcher reports missing app | `ai.opencode` is neither in `PATH` nor `/opt/OpenCode` |
