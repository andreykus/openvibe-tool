# Feature Specification: Desktop application shell

**Feature Branch**: `008-desktop-shell`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description: "нужно перевести приложение в русло десктопа — посмотреть, как это сделано, например, в OpenCode: там это обёртка к TUI-скрипту"

## Clarifications

### Session 2026-12-03

- Q: When the user quits the desktop app, should it also stop the driver service if the app started it? → A: Never stop the driver on quit; stopping the driver is always a separate explicit action.
- Q: What should the app do when its window is closed on a desktop without a tray/indicator? → A: The app exits; the driver keeps running; launching the icon opens the window again.
- Q: What should start at login when autostart is enabled? → A: The driver and the app, with the window hidden in the tray; the window opens from the tray.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Open VibeTool as a normal desktop app (Priority: P1)

A deck owner clicks the VibeTool icon in the application grid. A real application window
opens with the existing configuration UI — no browser, no address bar, no tab to keep track of.
The window shows the current profile, bindings, voice state and device status exactly as the local
page does today.

**Why this priority**: today the product looks like a background service plus a browser tab. A
desktop window is what makes it feel like a finished product and removes the "open localhost"
step for every user.

**Independent Test**: from a clean login, launch the desktop entry and verify the UI is usable
without opening a browser; then close the window and confirm the deck still works.

**Acceptance Scenarios**:

1. **Given** the package is installed and the driver is running, **When** the user launches the
   desktop entry, **Then** an application window shows the configuration UI with the active
   profile, layers and bindings.
2. **Given** the window is already open, **When** the user launches the entry again, **Then** the
   existing window is focused and no second window or second driver starts.
3. **Given** a change is saved in the window, **When** the user opens the local page in a browser,
   **Then** the same configuration is shown; and the reverse holds.

---

### User Story 2 - Keep the deck working when the window is closed (Priority: P2)

The user closes the window to get it out of the way. The deck keeps switching profiles, dictating
and sending shortcuts. A tray/indicator entry shows that VibeTool is running and lets the user
reopen the window or stop it deliberately.

**Why this priority**: the deck is a background input device; its usefulness must not depend on a
visible window.

**Independent Test**: close the window, use every deck control, then reopen the window from the
tray and confirm the state is intact.

**Acceptance Scenarios**:

1. **Given** the window is open and a tray is available, **When** the user closes it, **Then** the
   deck keeps working and a tray/indicator entry remains.
2. **Given** the window is closed, **When** the user activates the tray entry, **Then** the window
   reopens with the same state.
3. **Given** the tray entry, **When** the user chooses "Quit", **Then** the window and shell stop,
   while the driver service keeps running unless the user explicitly stops it.

---

### User Story 3 - Start at login and stay out of the way (Priority: P3)

The user enables "Start at login". After the next login the driver is ready before the first key
press, and the window does not steal focus; it can be opened from the tray when needed (when a tray
is available).

**Why this priority**: the deck should be usable immediately after login, like a keyboard, not
after finding and launching an app.

**Independent Test**: enable autostart, log out and back in, verify the deck responds without
opening the app, and that the tray entry is present.

**Acceptance Scenarios**:

1. **Given** autostart is enabled and a tray is available, **When** the user logs in, **Then** the
   driver is running, the app sits in the tray with its status, and the window stays hidden until
   requested.
2. **Given** autostart is enabled but no tray is available, **When** the user logs in, **Then** only
   the driver starts; the app opens when the user launches it.
3. **Given** autostart is disabled, **When** the user logs in, **Then** nothing starts until the
   user launches the desktop entry or the driver service is started another way.

---

### Edge Cases

- The driver is not running when the window opens: the window starts it (or offers a retry) and
  shows a clear status instead of a blank or broken page.
- The driver crashes while the window is open: the window shows "connection lost", keeps the last
  known state visible and reconnects automatically when the driver returns.
- The deck is unplugged: the window opens and reports the device as disconnected; configuration is
  still editable.
- The tray/indicator is unavailable (for example, a GNOME session without the AppIndicator
  extension): closing the window exits the shell and leaves the driver running, so no invisible
  process keeps running; the icon opens the window again and the driver can be stopped explicitly.
- A second launch happens while the first window is minimized or on another workspace: the
  existing window is restored and focused.
- The user closes the window during a voice recording: the recording ends safely (no orphaned
  recorder or microphone lock).
- The local port is already used by another copy: the app reports the conflict instead of opening
  a broken page.
- The session is Wayland or X11: the window behaves the same; features that are X11-only in the
  driver keep their existing availability messages.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The product MUST provide a desktop application entry (icon in the application grid)
  that opens the existing configuration interface in an application window without a browser,
  address bar or visible local URL.
- **FR-002**: The desktop window and the browser page MUST share one configuration and one running
  driver; a change saved in either place MUST appear in the other without a restart.
- **FR-003**: The application MUST be single-instance: a second launch MUST focus the existing
  window instead of creating a second window, second driver or second configuration.
- **FR-004**: Closing the main window MUST NOT stop the driver or interrupt deck input; the deck
  MUST continue to work with the window closed. With a tray available the shell hides there;
  without a tray the shell exits and the icon opens it again.
- **FR-005**: While the driver runs, the application MUST expose a tray/indicator entry with at
  least: open window, current connection/profile status, and quit the shell.
- **FR-006**: Quitting the shell MUST stop only the windowed application, regardless of which
  component started the driver; stopping the driver MUST be a separate explicit action available
  from the tray menu and the window. The user MUST be able to tell which of the two they are doing.
- **FR-007**: The application MUST offer an optional "start at login" setting, off by default.
  When enabled and a tray exists, the driver and the shell start after login with the window
  hidden in the tray; without a tray only the driver starts. The deck is ready either way.
- **FR-008**: If the driver is not running when the window opens, the application MUST start it and
  show a startup status; if startup fails, the window MUST show an actionable error instead of a
  blank page.
- **FR-009**: The window MUST remember its size and position between launches and MUST remain
  usable at the smallest supported desktop resolution.
- **FR-010**: The application MUST work fully offline: no network access is required to open the
  window, edit bindings or dictate.
- **FR-011**: The desktop application MUST be installed and removed by the existing package with no
  terminal commands, and MUST NOT overwrite user configuration on upgrade.
- **FR-012**: All user-visible strings MUST exist in the Russian, English and Chinese catalogs and
  use the display name "VibeTool"; technical ids and file paths stay unchanged.
- **FR-013**: The browser page MUST remain available for users who prefer it; the desktop shell
  MUST NOT remove or disable it.
- **FR-014**: The desktop shell MUST NOT start, stop, restart or reconfigure other background
  services (for example, the OpenCode service, the PTY host or voice backends). It talks only to
  the VibeTool driver and the existing local interface.
- **FR-015**: The window MUST be operable by keyboard alone and expose accessible names and roles
  for its controls; a full WCAG audit is out of scope for this feature.

### Key Entities

- **Desktop shell**: the windowed application that hosts the existing UI and talks to the local
  driver; owns window state, tray entry and autostart preference.
- **Driver service** (also “driver”): the existing background component that owns the device,
  gestures, voice and configuration; unchanged as the single source of truth. The desktop shell is
  a client of it.
- **Window state**: last size, position, maximized/minimized state and visibility at login.
- **Tray state**: running/stopped, device connected or not, active profile, voice state.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: From a cold login, a single click on the icon shows a usable window in under 3
  seconds on the reference machine, and the deck responds to input immediately after login.
- **SC-002**: 100% of deck functions (keys, knob, rotation, voice, profile switching) keep working
  with the window closed.
- **SC-003**: A first-time user can install, launch and change one binding without opening a
  terminal or a browser address bar.
- **SC-004**: A binding saved in the desktop window is visible in the browser page within 2 seconds
  (and the reverse), with no restart.
- **SC-005**: Launching the app twice never produces more than one window or more than one driver
  process.
- **SC-006**: The idle desktop shell uses no more than 2% CPU on the reference machine and does not
  keep the microphone or input device busy.
- **SC-007**: At least 90% of first-time users in a five-person usability check open the app,
  change a binding and close the window without help.
- **SC-008**: A keyboard-only user can open the window, switch layers, change one binding and
  close the window without a mouse.

## Assumptions

- Target platform is Linux with GNOME on Ubuntu 24.04/24.10; macOS and Windows are out of scope.
- The desktop shell is a thin wrapper around the existing local UI and driver, following the
  OpenCode Desktop pattern: it does not reimplement the configuration UI or the device logic. It
  may bundle Electron as a non-privileged component (constitution 2.0.0); the driver stays
  standard-library-only and the package grows by the bundled runtime.
- The driver remains a per-user background service; the shell is a client of it. The browser page
  stays supported.
- "Quit" means quit the shell. Stopping the driver is a separate action, because the deck should
  keep working when the window is closed.
- Autostart is opt-in and stored in the existing per-user settings, not in the deck configuration.
- The tray uses the standard desktop indicator mechanism; if the desktop does not provide one,
  the window remains the primary surface, closing it exits the shell, and the driver keeps running.
- The existing package and configuration path stay authoritative; the shell adds an entry point and
  window management, not a second settings store.
