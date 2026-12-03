# Tasks: OpenCode Voice-Plugin Integration

**Status**: implemented

- [X] T001 Investigate in-app injection: SDK `tui.prompt.append` is an ephemeral event without a public publisher; `POST /tui/append-prompt` answers 405; GUI plugins would duplicate speech engines
- [X] T002 Add `opencode-voice` and `opencode-voice-desktop` presets with the plugin hotkey (`CTRL+R`) in `vibetool/presets.py`
- [X] T003 Keep `opencode` / `opencode-desktop` on the built-in push-to-talk as the offline fallback
- [X] T004 Catalog keys for both new profiles in `locales/{zh,en,ru}.json`
- [X] T005 Tests: variants send `CTRL+R`, built-in profiles unchanged in `tests/test_follow.py`
- [X] T006 Document the two profile families and the AU05 microphone in `README.md`
- [X] T007 Daemon: `GET /api/voice` with a Host-only check and `Access-Control-Allow-Origin: *` (`vibetool/server.py`)
- [X] T008 Plugin: `contrib/opencode-vibetool-voice/{package.json,gui.cjs}` — one `ComposerPill`, ru/en labels, 800 ms poll
- [X] T009 Installer: `vibetool --install-opencode-plugin` / `--remove-opencode-plugin` (`vibetool/opencode_plugin.py`)
- [X] T010 Tests: endpoint + origin boundary (`tests/test_voice_api.py`), bundle evaluated with a stubbed `require` (`tests/plugin-pill.test.mjs`), installer (`tests/test_opencode_plugin.py`)
- [X] T011 Package the plugin under `/usr/lib/vibetool/contrib/` in `scripts/build-deb.sh`
