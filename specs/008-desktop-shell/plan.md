# Implementation Plan: Desktop application shell

**Branch**: `008-desktop-shell` | **Date**: 2026-12-03 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/008-desktop-shell/spec.md`

**Note**: Constitution 2.0.0 allows Electron/TypeScript for the non-privileged `desktop/`
component while `vibetool/` stays standard-library-only. The shell follows the OpenCode Desktop
and AionUi architecture: a thin desktop client over a local HTTP driver.

## Summary

Add a TypeScript/Electron desktop entry, `vibetool-desktop`, that hosts the existing local UI in a
window, keeps the driver service independent, supports single-instance activation, a tray, optional
start at login, remembered window geometry, and a clear separation between "quit the shell" and
"stop the driver". The shell reuses `vibetool/` and the `/api/*` server; no device or configuration
logic is duplicated. Unlike OpenCode/AionUi it does not bundle a backend: the driver stays a system
service and the shell is a client of it.

## Technical Context

**Language/Version**: TypeScript 5.x on Node 22 (Electron's Node), Electron pinned in
`desktop/package.json`

**Primary Dependencies**: `electron`, `typescript`, `esbuild` (build only), `vitest` (dev only);
no UI framework — the window loads the existing vanilla UI. System libraries required by Electron
are declared in `packaging/control`.

**Storage**: `~/.config/vibetool/desktop.json` for window geometry and autostart preference;
`~/.config/autostart/bushoff-ulanzi.desktop` for start-at-login; deck configuration stays in
`~/.config/vibetool/config.json` and is not duplicated

**Testing**: `vitest` for pure shell logic (geometry validation/clamping, autostart file, driver
start command, navigation policy); `tsc --noEmit` typecheck; manual `quickstart.md` walkthrough;
existing 171 Python + 21 Node tests stay green

**Target Platform**: Ubuntu 24.04/24.10, GNOME on Wayland or X11

**Project Type**: desktop application shell (Electron main process + existing web UI)

**Performance Goals**: window usable within 3 s of a cold click; idle shell ≤2% CPU; no input or
microphone held while idle

**Constraints**: offline only; single instance; driver survives shell quit; shell never touches
other services (OpenCode, PTY, voice backends); `contextIsolation: true`, `nodeIntegration: false`,
window loads only `http://127.0.0.1:8765`; the `.deb` grows by the bundled Electron runtime
(~150 MB installed), accepted by the owner

**Scale/Scope**: one user session per machine; one window; one tray entry; six shell modules plus
packaging and tests

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Standard Library Only** — PASS under the 2.0.0 desktop-shell exception: `vibetool/` remains
  standard-library-only; `desktop/` is non-privileged, performs no device I/O, and talks to the
  driver only over the local HTTP API. Electron and its dependency tree are pinned in
  `desktop/package.json`.
- **II. Layered Device Pipeline** — PASS. The shell is an interface edge; it never imports
  `device.py`, `protocol.py`, `gestures.py` or `runtime.py`.
- **III. Single Config Schema** — PASS. Deck configuration stays in `config.json`; the shell stores
  only window/autostart preferences.
- **IV. Device Compatibility Evidence** — PASS. No device or protocol changes.
- **V. Automated Tests and Package Build Are the Gate** — PASS. `npm run typecheck`, `npm test`,
  `ruff`, the Python/Node suites and the `.deb` build remain the completion gate.

No violations. Complexity Tracking records the package-size trade-off and the rejected
system-webview alternative.

## Project Structure

### Documentation (this feature)

```text
specs/008-desktop-shell/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── shell-cli.md
│   ├── desktop-settings.md
│   ├── autostart-entry.md
│   ├── tray-menu.md
│   └── driver-http.md
└── tasks.md              # created later by /speckit.tasks
```

### Source Code (repository root)

```text
desktop/
├── package.json          # pinned electron/typescript/esbuild/vitest
├── tsconfig.json
├── src/
│   ├── main.ts           # app lifecycle, single instance, window/tray wiring
│   ├── window.ts         # BrowserWindow, geometry, navigation policy
│   ├── tray.ts           # Tray menu and status
│   ├── driver.ts         # ensure the driver service is running; never stop it
│   ├── autostart.ts      # XDG autostart entry
│   └── settings.ts       # desktop.json load/save/clamp
└── test/
    ├── settings.test.ts
    ├── autostart.test.ts
    └── driver.test.ts

vibetool/                  # unchanged device runtime, stdlib-only
web/                      # unchanged UI, loaded from http://127.0.0.1:8765
packaging/
├── control               # Electron system libraries
└── vibetool-desktop.desktop
```

**Structure Decision**: the shell is a separate `desktop/` TypeScript project built with esbuild
into `desktop/dist`, packaged under `/opt/vibetool-desktop` with a `/usr/bin/vibetool-desktop`
launcher. It is a pure HTTP client of the driver; no code is shared with `vibetool/` except the
documented API and the UI served by the driver.

## Complexity Tracking

| Trade-off | Why needed | Simpler alternative rejected because |
|-----------|------------|--------------------------------------|
| Bundled Electron/Chromium (~150 MB installed) | The owner chose parity with OpenCode Desktop/AionUi and a TypeScript shell | WebKitGTK keeps the package small but was explicitly rejected when the owner allowed Electron; Tauri adds a Rust toolchain without the same reference architecture |
| Separate `desktop/` dependency tree | Electron cannot be installed through the Python/system-only rule | Putting Electron under `vibetool/` would mix the privileged runtime with a browser runtime; the exception is scoped to a non-privileged client |

## Phase 0: Research

See [research.md](./research.md). Decisions cover the Electron shell, reuse of the existing UI,
driver lifecycle, single instance, tray fallback, autostart, geometry, packaging, security and the
OpenCode/AionUi reference architecture.

## Phase 1: Design

See [data-model.md](./data-model.md), [contracts/](./contracts/), and
[quickstart.md](./quickstart.md).

## Post-Design Constitution Check

- `vibetool/` remains untouched and stdlib-only; the exception is confined to `desktop/`.
- The shell only reads `/api/state` and hosts the existing UI; no device imports.
- `desktop.json` is separate from the deck schema and is validated on load.
- `npm run typecheck`, `npm test`, `ruff`, the Python/Node suites and the `.deb` build gate the
  change; GUI behaviour is validated by quickstart.
- Result: PASS under constitution 2.0.0.
