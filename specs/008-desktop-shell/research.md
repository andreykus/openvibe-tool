# Research: Desktop application shell

**Feature**: `008-desktop-shell` | **Date**: 2026-12-03

## Reference: how OpenCode Desktop is built (TypeScript/Electron)

Inspected the installed OpenCode Desktop 2.4.2 (`/opt/OpenCode/resources/app.asar`,
`~/.config/ai.opencode.desktop`) as the behavioural reference requested in the input.

Observed structure:

- **Electron main process + preload + renderer.** The app ships a ~254 MB `app.asar` with a
  TypeScript/SolidJS renderer served through the custom `oc://renderer` scheme; it embeds Chromium
  instead of using the system browser.
- **A background service is the source of truth.** The window talks to
  `opencode-cli serve --service` (a per-user service on `127.0.0.1`) and is only a client of it.
- **Single instance + second-instance routing.** A second launch does not create a second window;
  it forwards its arguments to the running instance (`deep link received via second-instance`).
- **Public deep links as the automation surface.** `opencode://new-session?directory=<folder>`
  reaches the running app and calls the app's own `tabs.newDraft`, which is why VibeTool uses the
  same mechanism for the knob instead of synthesising `Ctrl+N`.
- **Menu accelerators are platform-specific.** The "New session" menu item declares
  `accelerator: { macos: "Cmd+N" }`; on Linux the accelerator is absent, which is why the desktop
  profile needs its own approach.
- **Window state is persisted** in `window-state-*.json` under the app config directory.
- **The shell owns presentation only.** Configuration, sessions and execution live in the service;
  the window can close without stopping the service.

What we reuse conceptually: thin shell, one running instance, service as the source of truth,
explicit quit vs service stop, deep-link-style activation, persisted window state.

What we adopt: the thin-shell pattern and, after the owner allowed it, Electron/TypeScript for the
non-privileged `desktop/` component. Constitution 2.0.0 scopes the bundled-runtime exception to
that directory; `vibetool/` stays standard-library-only and keeps all device access.

## Reference: how AionUi is built (Electron/TypeScript, `iOfficeAI/AionUi`)

AionUi is another current example of the same architectural family, with one important difference:
it bundles its runtime.

Its own architecture document describes **three runtimes**:

| Runtime | Role | Location |
|---------|------|----------|
| Renderer | React UI in a Chromium window | `packages/desktop/src/renderer/` |
| Main process | Electron/Node: windows, tray, dialogs, notifications, theme, updates, startup | `packages/desktop/src/process/` |
| `aioncore` | standalone backend binary, HTTP server on `127.0.0.1` | bundled in `resources/bundled-aioncore/` |

Key points:

- The renderer has **two channels**: an IPC bridge through `preload/` for OS capabilities, and
  plain HTTP through `httpBridge` for product data. The main process is not in the data path.
- The main process **spawns and supervises** `aioncore`; the backend owns conversations, agents,
  models, MCP, scheduled tasks and persistence.
- The same renderer also runs as a WebUI (`packages/web-host`, `packages/web-cli`); platform
  adapters in `common/platform/` keep it shell-agnostic. This mirrors our decision to keep the
  browser page supported and load the same UI in the desktop window.
- Tray, window lifecycle, theme, notifications and auto-update live in the Electron main process.
- Testing is Vitest with an ≥80% target; the monorepo uses bun, oxlint and oxfmt.

Comparison with this plan:

- **Borrowed**: thin shell + local HTTP backend as the single source of truth; shell owns window,
  tray, lifecycle and startup; UI shared between desktop and browser; no product logic in the
  shell.
- **Different**: AionUi bundles both Chromium and `aioncore` into the installer and supervises the
  backend itself. We now bundle Electron too (constitution 2.0.0), but not the driver: it must
  survive the shell (Q1), so it stays a system service and the shell only ensures it is running.
- **Different distribution**: AionUi ships cross-platform installers with an auto-updater; VibeTool
  ships a Debian package updated through apt, so auto-update stays out of scope.

## Decisions

### D1. Shell stack: Electron + TypeScript

- **Decision**: implement `vibetool-desktop` as a TypeScript Electron main process (`desktop/`),
  reusing the existing web UI in a `BrowserWindow`, with the runtime pinned in
  `desktop/package.json`.
- **Rationale**: the owner asked for the same architecture as OpenCode Desktop and AionUi, both
  Electron/TypeScript; it gives a proven tray/window/single-instance toolkit and the fastest path.
  Constitution 2.0.0 explicitly allows it for the non-privileged `desktop/` component only.
- **Alternatives considered**: GTK 3 + WebKitGTK 4.1 in Python (small package, system runtime, but
  explicitly rejected by the owner after the Electron decision); Tauri (Rust toolchain, system
  webview, not the same reference architecture); Chromium `--app=` (no tray/autostart control).

### D2. Host the existing UI, do not fork it

- **Decision**: the window loads `http://127.0.0.1:8765/` and shares the driver's state; the shell
  blocks navigation to any other origin and opens external links in the system browser.
- **Rationale**: one UI, one configuration schema, no drift. The browser page stays supported as a
  fallback.
- **Alternatives considered**: bundling a second copy of `web/` inside the shell (drift, duplicate
  assets); a native rewrite of the settings UI (months of work, no user value).

### D3. Driver lifecycle: client, ensure-running, never stop

- **Decision**: the shell treats the driver as an independent per-user service. If it is not
  running, the shell starts it via `systemctl --user start vibetool.service`, with a
  `Popen(["/usr/bin/vibetool"], start_new_session=True)` fallback when systemd is unavailable.
  Quit never stops it; "Stop driver" is an explicit tray/window action.
- **Rationale**: Q1 clarification; the deck must survive closing or quitting the window, and other
  services must not be touched (Q-note).
- **Alternatives considered**: shell-owned child process (would die with the shell, contradicting
  Q1); stopping on quit (breaks the deck).

### D4. Single instance: GApplication identity

- **Decision**: use `Gtk.Application` with a unique application id (`ru.bushoff.VibeTool`) and
  `Gio.ApplicationFlags.HANDLES_COMMAND_LINE`; a second launch calls `activate` on the primary
  instance, which restores and focuses the window.
- **Rationale**: built into GIO, no lock files or sockets to clean up, works on Wayland and X11.
- **Alternatives considered**: PID/lock file (stale locks); Unix socket (more code, same result).

### D5. Tray: AppIndicator when available, graceful absence

- **Decision**: use `AppIndicator3`/`AyatanaAppIndicator3` when the typelib and the GNOME
  extension are present; otherwise run without a tray. With a tray, closing hides the shell there;
  without a tray, closing exits the shell and the icon reopens it (Q2).
- **Rationale**: matches the Q2/Q3 answers and the spec's no-tray edge case; AppIndicator is the
  supported GNOME mechanism and the extension is installed on Ubuntu.
- **Alternatives considered**: `Gtk.StatusIcon` (deprecated, invisible on GNOME); always exit on
  close (would make "start hidden in tray" impossible).

### D6. Autostart: per-user XDG entry

- **Decision**: the app writes/removes `~/.config/autostart/bushoff-ulanzi.desktop` when the user
  toggles "Start at login". The entry runs `vibetool-desktop --hidden`. With a tray it starts hidden
  there and ensures the driver; without a tray it starts the driver and exits (Q3).
- **Rationale**: autostart is a per-user preference, off by default; no root or global systemd
  enablement is needed, and the existing service unit stays untouched.
- **Alternatives considered**: enabling the systemd user unit globally (contradicts off-by-default
  and would start the driver even when the user disabled autostart); a root-level autostart file
  (wrong scope).

### D7. Window geometry in `desktop.json`

- **Decision**: persist size, position and maximized state in
  `~/.config/vibetool/desktop.json` with the same atomic-write discipline as the config; clamp the
  restored rectangle to the visible monitor so a disconnected screen cannot hide the window.
- **Rationale**: small, validated, separate from the deck schema; matches existing config habits.
- **Alternatives considered**: GSettings (extra schema install), storing in `config.json`
  (violates single-purpose schema separation).

### D8. Packaging and dependencies

- **Decision**: extend the existing `.deb` with the built Electron app under
  `/opt/vibetool-desktop`, `/usr/bin/vibetool-desktop`, a desktop entry and the icon. Electron's
  system libraries (GTK 3, NSS, ALSA, X11/Wayland libs) are declared in `packaging/control`.
- **Rationale**: one product, one install; the browser page and the driver keep working even if
  the user never opens the shell.
- **Alternatives considered**: a separate `vibetool-desktop` package (two installs, version skew);
  downloading Electron at first run (breaks offline install and reproducibility).

### D9. Testing strategy

- **Decision**: unit-test the pure modules (settings validation and clamping, autostart file
  content, driver start command, navigation allow-list) with `vitest`; typecheck with
  `tsc --noEmit`; validate the real window, tray and autostart through `quickstart.md`.
- **Rationale**: most regressions live in state and policy, not in pixel rendering; the package
  build remains the gate.
- **Alternatives considered**: full Electron UI automation (slow, flaky on CI, not needed for the
  acceptance criteria).

## Resolved unknowns

No `NEEDS CLARIFICATION` items remain in the plan's Technical Context. The Electron vs system
webview choice was resolved by the owner in favour of Electron; constitution 2.0.0 records the
scoped exception.
