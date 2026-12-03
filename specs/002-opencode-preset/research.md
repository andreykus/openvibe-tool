# Research: OpenCode Preset

**Feature**: `specs/002-opencode-preset/` | **Date**: 2026-12-03

## Decision 1 — Bindings come from OpenCode's published keybinds

**Decision**: top = held `RIGHTALT`; middle = `ENTER`; bottom = `ESC`; knob press = `CTRL+P`;
rotation = `CTRL+X` then `N` / `C`.

**Rationale**: OpenCode documents `input.submit = return`, `session.interrupt = escape`,
`command.palette.show = ctrl+p`, `leader = ctrl+x` with `session.new = <leader>n` and
`session.compact = <leader>c`. Matching the documented defaults means the preset works without
changing OpenCode's configuration.

**Alternatives considered**: emulating mouse clicks on the UI (rejected: coordinates, focus and
theme fragile); inventing shortcuts and asking users to rebind (rejected: defeats a preset);
`CTRL+D` from WorkBuddy (rejected: it deletes or exits in OpenCode).

## Decision 2 — Two profiles, not one

**Decision**: `opencode` for the terminal and `opencode-desktop` for the Electron app, with the same
binding layout.

**Rationale**: the terminal window is identified by the GNOME Terminal role (`vibetool-opencode`),
the desktop app by its WM class (`ai.opencode.desktop`). One profile cannot be matched by both, and
per-app profile switching would otherwise require manual rebinding. Separate ids also let a user
edit one surface without touching the other.

**Alternatives considered**: one profile plus manual switching (rejected: the follow rule could not
target both windows); matching by window title (rejected: TUI rewrites it).

## Decision 3 — Launchers activate their profile through the local API

**Decision**: `vibetool-opencode` and `vibetool-opencode-desktop` call `POST /api/profile` before
starting the tool; the call is best effort with a one-second timeout.

**Rationale**: the launcher already knows which surface is starting, so it can select the right
profile without relying on window detection. Reading the token from `/api/state` requires no new
credentials; failure to reach the daemon (not running) must not block the launch.

**Alternatives considered**: writing `config.json` from the launcher (rejected: the file is the
device contract and would be rewritten on every start); asking the user to switch manually
(rejected: friction).

## Decision 4 — Profile switch is session-scoped

**Decision**: `POST /api/profile` changes the active profile in memory only and returns `400` for an
unknown id.

**Rationale**: the persisted active profile belongs to the user's saved layout; a launcher should
not silently rewrite it. A restart returns to the saved profile, which matches the "session
selection" behaviour of the existing follow feature.

**Alternatives considered**: persisting the change (rejected: surprising on every launch); a second
"temporary" selection field (rejected: extra schema surface).

## Decision 5 — Rotation runs commands as leader macros

**Decision**: rotation actions are two-step macros (`CTRL+X`, 60 ms, `N`/`C`).

**Rationale**: rotation controls accept a single action and fire one pulse per detent; a macro is
the only existing action type that can send a key sequence. The 60 ms gap lets the TUI register the
leader before the second key.

**Alternatives considered**: a new "command" action type (deferred to the stdio/plugin feature);
shelling out to the OpenCode CLI per detent (rejected: process storm, latency).

## Decision 6 — Desktop binary discovery

**Decision**: resolve `ai.opencode` from `PATH`, then `/opt/OpenCode/ai.opencode`, otherwise fail
with a localized message.

**Rationale**: this machine installs the app to `/opt/OpenCode` while the launcher also publishes
`/usr/bin/ai.opencode`; covering both keeps the launcher portable across installs.

**Alternatives considered**: `gtk-launch ai.opencode.desktop` (rejected: no guarantee the entry
exists); hard-coding `/opt` (rejected: not all installs use it).

## Decision 7 — Follow rules cover both surfaces, X11 only

**Decision**: "add CLI follow" creates a role rule for the terminal and a WM-class rule for the
desktop app, pointing at their respective profiles.

**Rationale**: one click should wire both. On Wayland the feature reports itself unavailable, as it
does for every other application — the preset still works, only automatic switching does not.

**Alternatives considered**: X11-only desktop rule (rejected: it would silently do nothing);
skipping the desktop rule (rejected: the user would have to add it by hand).

## Decision 8 — Display name stays separate from identifiers

**Decision**: profile ids, binaries and config keys remain ASCII (`opencode`, `vibetool-*`); only
user-visible names follow the product name (VibeTool).

**Rationale**: renaming identifiers would break existing configs, desktop entries and systemd units
without user benefit.

**Alternatives considered**: renaming everything (rejected: migration cost, no functional gain).
