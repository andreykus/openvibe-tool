<!--
Sync Impact Report
==================
Version change: 1.1.0 → 2.0.0
Bump rationale: MAJOR — Principle I is redefined with a scoped exception for the desktop
shell, which may use a bundled desktop runtime (Electron/Chromium) and TypeScript. The
device runtime remains standard-library-only; the shell stays non-privileged and talks to
the driver only over the local HTTP API. This follows the OpenCode Desktop and AionUi
architecture requested by the owner.
History: (scaffold, unversioned) → 1.0.0 at ratification; 1.0.1 recorded the Russian
documentation decision; 1.1.0 adopted linting; 2.0.0 allows the Electron/TypeScript desktop
shell.

Modified principles:
  I. Standard Library Only — device runtime unchanged; new scoped desktop-shell exception.

Added sections:
  Technology & Platform Constraints — desktop shell stack, security and packaging rules.
  Development Workflow & Quality Gates — desktop typecheck/test gate.

Removed sections: none

Deferred items:
  Resolved in 1.0.1: DOCS_LANGUAGE — documentation is Russian, Chinese remains an
    interface locale.
  Resolved in 1.1.0: LINT_POLICY — ruff (correctness rules) and `.editorconfig`.
  Resolved in 2.0.0: DESKTOP_RUNTIME — Electron/TypeScript is allowed for `desktop/`,
    not for `vibetool/`.
  No deferred items remain.

This report records the amendment and is kept as governance history.
-->

# VibeTool AU05 Driver Constitution

## Core Principles

### I. Standard Library Only

Runtime code under `vibetool/` MUST depend exclusively on the Python standard library
(Python 3.8+) and the Linux interfaces it wraps (`/dev/hidraw*`, `/dev/input/event*`,
`/dev/uinput`, `/proc`, XDG files). No pip-installable, vendored, or compiled runtime
dependency may be introduced; anything provided by the operating system MUST be declared
in the Debian control file under `packaging/` instead.

**Desktop-shell exception.** A separate, non-privileged component under `desktop/` MAY use
Electron/Chromium and TypeScript. It MUST NOT perform device I/O, open `/dev/*` or run as
root; it talks to the driver only through the local HTTP API. Its dependency tree lives in
`desktop/package.json`, is pinned, and is not imported by `vibetool/`. The device runtime
stays standard-library-only, so the privileged surface remains auditable regardless of the
shell.

Rationale: the driver must install and run on stock Ubuntu 20.04–24.04 with the system
interpreter, stay auditable as a device-privileged component, and keep the `.deb`
self-contained. The web UI follows the same rule: vanilla ES modules served as static
files, no bundler, no frontend framework. The desktop shell is a replaceable presentation
client, not part of the device pipeline.

### II. Layered Device Pipeline

Layers and their allowed direction of knowledge are fixed:

- `protocol.py` owns byte formats and MUST NOT perform I/O, read config, or run actions.
- `device.py` owns hidraw/evdev I/O and reporting; it MUST NOT know about actions, pages, or lighting policy.
- `events.py` and `gestures.py` translate raw events into gestures and MUST NOT touch the device.
- `runtime.py` is the only orchestrator that wires device, gestures, actions, config, lighting, and battery.
- `actions.py`, `uinput.py`, `voice.py`, `follow.py` are leaves: they may use config and system calls, never import `runtime`.
- `server.py`, `web/`, and `__main__.py` are interface edges; they talk to the runtime/config but never to `device.py` internals.

A change that requires an upward import (for example `device.py` importing `runtime.py`)
MUST instead move the behavior to the higher layer. Rationale: the device layer is the part
that can brick or confuse hardware; keeping it isolated preserves testability without
hardware and prevents protocol churn from leaking into UI or action code.

### III. Single Config Schema, Mirrored on the Client

`vibetool/config.py` is the single source of truth for the configuration schema stored at
`$XDG_CONFIG_HOME/vibetool/config.json`. Every schema change MUST be applied in the same
change to `web/model.mjs` (client-side validation/defaults), to the tests that cover both
sides, and MUST keep existing user files loadable — through explicit migration or default
fill, never by silently dropping unknown keys or resetting a profile.

Rationale: two implementations of one schema already exist (Python and browser). Drift
between them produces configurations the driver accepts but the UI cannot render, or worse,
silent loss of a user's key bindings after an update.

### IV. Device Compatibility Evidence

Any change to `protocol.py` or `device.py` MUST be justified by observed device behavior:
captured report bytes, `vibetool --diagnose` output, or sniffed traffic. Speculative packet
formats MUST NOT be merged. The driver MUST keep detecting the AU05 by VID/PID
`fff1:00dd`, MUST hold both hidraw interfaces open (keepalive against the firmware's
four-second idle disconnect), and MUST treat unknown report IDs as ignorable rather than
fatal.

Rationale: the AU05 has no published protocol; every byte format in this repository is
reverse engineered. Unverified guesses produce intermittent, hard-to-attribute hardware
faults, and a fatal parse path turns a firmware quirk into a dead device.

### V. Automated Tests and Package Build Are the Gate

A change is complete only when all of the following pass locally:

- `ruff check .`
- `python3 -m unittest discover -s tests`
- `node --test tests/model.test.mjs`
- `node --check` on each `web/*.mjs` plus `web/app.js`
- `sh scripts/build-deb.sh`

New behavior MUST add or extend a test in the matching file (`test_core.py` for
protocol/actions/config, `test_runtime_api.py` for the HTTP API, `test_voice.py`,
`test_follow.py`, `test_workspace.py`, `tests/model.test.mjs` for the web model). A bug fix
MUST include the assertion that fails before the fix. Changes that cannot be covered without
hardware MUST state that explicitly in the PR and add a `--simulate` test where possible.

Rationale: the CI matrix (Ubuntu 20.04, 22.04, 24.04 plus Node 22) is the only guarantee
that stdlib-only code and the `.deb` still work across the supported distributions.

## Technology & Platform Constraints

- **Runtime**: Python 3.8+ standard library; system packages only through the `.deb`
  `Depends:` (currently `python3-gi`, `gir1.2-gtk-3.0`, `libgtk-3-bin`, `pulseaudio-utils`,
  `wmctrl`, `x11-utils`, `xdg-utils`, `udev`, `systemd`, `kmod`, `adduser`).
- **Frontend**: static ES modules under `web/`; no build step, no package manager, no
  framework. All UI strings MUST go through `web/i18n.mjs` with both `zh` and `en` entries.
- **Desktop shell**: Electron + TypeScript under `desktop/`, pinned in `desktop/package.json`.
  `contextIsolation` MUST stay on and `nodeIntegration` off; the window MUST load only
  `http://127.0.0.1:8765` and MUST NOT embed a remote origin. Auto-update is out of scope.
  The bundled runtime increases the `.deb` size substantially; this is an accepted trade-off.
- **Privileges**: the daemon runs as the logged-in user under a systemd user unit and MUST
  NOT require root. Device access comes from udev `uaccess` for hidraw/input and from the
  `vibetool-input` group for `/dev/uinput`.
- **Network**: no outbound calls by default. The only permitted network path is the
  user-configured speech-to-text endpoint used by `voice.py`, and it MUST be inert when
  unset or when the user disables voice input.
- **Session support**: Wayland is the primary target. X11-only capabilities (window
  following via `wmctrl`, automatic paste) MUST be presented as unavailable rather than
  half-working. Features that depend on GNOME/Fcitx5 MUST be documented as optional.
- **Localization**: interface locales are `zh`, `en` and `ru`; the Russian catalog is complete and
  the project language (default when the system locale is unsupported) is `ru`. Product terms
  (`profile`, `layer`, `gesture`, `binding`, `knob`, `hold`, `double press`, `preview`, `follow`)
  stay in English in every locale. Repository documentation (`README.md`, `docs/*.md`) is Russian;
  Chinese remains an interface locale only. Voice input must work offline by default: network
  backends are opt-in, and a loopback endpoint counts as local.

## Development Workflow & Quality Gates

- **Before committing**: the four gates of Principle V pass; `git status` contains no build
  output (`dist/` is ignored) and no local config or environment files.
- **Commit messages**: `<area>: <summary>` where `<area>` is one of `feat`, `fix`, `docs`,
  `test`, `packaging`, `refactor`. Existing history is inconsistent; new commits follow the
  rule.
- **Spec-driven work**: feature specifications live in `specs/<feature>/` (`spec.md`,
  `plan.md`, `tasks.md`). Migrated, pre-existing behavior is marked `status: migrated`.
- **Dependency or platform changes**: adding any runtime dependency, raising the Python
  floor, dropping a supported Ubuntu release, or changing the udev/systemd contract requires
  a constitution amendment, not just a code change.
- **Hardware claims**: a change that touches detection, keepalive, lighting, battery, or
  voice capture MUST state how it was verified (device model, distro, session type), or be
  labeled unverified in the PR.
- **Linting**: `ruff check .` is mandatory and runs in CI before the tests. The rule set is
  correctness-only (`F` and `E9` in `.ruff.toml`): undefined names, unused imports, syntax. The
  browser code has no package manager and is linted with `node --check` plus the test suites;
  the desktop shell MUST pass `npm run typecheck` and `npm test` in `desktop/`. Formatting is not
  enforced — match the surrounding style (4 spaces Python, 2 spaces TypeScript/JavaScript) and
  keep `.editorconfig` settings intact.

## Governance

This constitution supersedes ad-hoc conventions in the repository. When code and this
document disagree, the discrepancy is a defect in one of them and MUST be resolved in the
same change.

**Amendments**: proposed through a pull request that edits this file, states the rationale,
and includes a Sync Impact Report comment describing version change, modified principles,
and any deferred placeholders. Amendments that contradict Principle I, II, or IV require
maintainer approval beyond a single author's self-merge.

**Versioning**: semantic. MAJOR for removing or redefining a principle, MINOR for adding a
principle or materially extending guidance, PATCH for clarifications and wording. The
version line below MUST be updated together with the amendment.

**Compliance review**: every pull request states which principles it touches and how the
gates of Principle V were run; reviewers reject changes that bypass the gates without a
documented reason. CI is authoritative over local claims.

**Version**: 2.0.0 | **Ratified**: 2026-12-02 | **Last Amended**: 2026-12-03
