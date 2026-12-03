# Feature Specification: Packaging & CI

**Feature Branch**: `main` (pre-existing feature, migrated)

**Created**: 2026-12-02

**Status**: migrated

**Input**: Reverse-engineered from `packaging/`, `scripts/build-deb.sh`,
`.github/workflows/check.yml` and the optional voice units in `packaging/voice/`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Install with one package (Priority: P1)

A user builds a `.deb` and installs it; system integration (service, autostart, menu entry, udev,
module load) is in place without manual file copying.

**Why this priority**: the project is a desktop driver; installation is the product.

**Independent Test**: build and install in a container (as CI does for the build step).

**Acceptance Scenarios**:

1. **Given** a checkout, **When** `sh scripts/build-deb.sh` runs, **Then** `dist/vibetool_<version>_all.deb`
   is produced with sources, web assets, wrappers, units, udev rule, module-load config, docs and
   license.
2. **Given** the package installed, **When** the desktop session starts, **Then**
   `vibetool-session` imports session variables and starts `vibetool.service` as a user unit.
3. **Given** the package installed, **When** the user opens the menu, **Then** a `VibeTool` entry
   runs `vibetool-open` (browser UI).

### User Story 2 - Device access without root (Priority: P1)

udev grants hidraw/input access to the seated user and `/dev/uinput` to a dedicated group; the
daemon never runs as root.

**Why this priority**: a driver that needs root is a security regression.

**Independent Test**: inspect the installed rule and group after installation.

**Acceptance Scenarios**:

1. **Given** the installed rule, **When** the AU05 is attached, **Then** `fff1:00dd` input and
   hidraw nodes carry `TAG+="uaccess"` and `MODE="0660"`.
2. **Given** the rule, **When** evaluated, **Then** it applies before `73-seat-late.rules` so
   `uaccess` ACLs are not overridden (file is numbered `70-`).
3. **Given** `postinst`, **When** run, **Then** the `vibetool-input` group exists, `uinput` is
   loaded, udev rules are reloaded and the user is told to add themselves to the group.

### User Story 3 - Optional Fcitx5 voice stack (Priority: P2)

Users who want fcitx5-based dictation get unit files and wrappers; they are not required for the
core daemon.

**Why this priority**: optional integration, shipped to avoid users hand-writing units.

**Independent Test**: unit syntax check and manual enablement.

**Acceptance Scenarios**:

1. **Given** the wrappers, **When** the user runs `vibetool-voice status`, **Then** the state of
   `vibetool-input`, `vibetool-voice-pipewire`, `vibetool-voice-policy`, `vibetool-vinput` and
   `vibetool-fcitx5` is printed without credentials.
2. **Given** `offline`/`api` subcommands, **When** used, **Then** the vinput provider is switched
   and the service restarted; the API path refuses when no key is configured.

### User Story 4 - CI proves the package on supported releases (Priority: P1)

Every push builds and tests on Ubuntu 20.04, 22.04 and 24.04, plus a frontend job.

**Why this priority**: the stdlib-only claim and the `.deb` are only credible if CI proves them.

**Independent Test**: workflow file review; CI runs on push/PR.

**Acceptance Scenarios**:

1. **Given** a push or PR, **When** CI runs, **Then** the Python job installs `python3` and
   `dpkg-dev` in each container, runs `python3 -m unittest discover -s tests` and builds the `.deb`.
2. **Given** a push, **When** the frontend job runs, **Then** Node 22 executes
   `node --test tests/model.test.mjs` and syntax-checks `app.js` plus every `web/*.mjs`.
3. **Given** a failing build or test, **When** the job ends, **Then** the workflow fails.

### User Story 5 - Release artifacts (Priority: P3)

Releases publish a `.deb` built from a tag.

**Why this priority**: distribution convenience, not required for local use.

**Independent Test**: `.github/workflows/release.yml` review.

**Acceptance Scenarios**:

1. **Given** a release workflow run, **When** it completes, **Then** the `.deb` is attached to the
   release (see the workflow for exact triggers).

### Edge Cases

- The build script works from any working directory (`CDPATH= cd` to the repo root).
- The staging directory is removed on exit, interrupt and termination (`trap`).
- `dist/` is created on demand and stays out of version control.
- Version is read from `vibetool/__init__.py`, never hard-coded in the script.
- `--root-owner-group` keeps artifacts reproducible regardless of the builder's uid.
- The user unit deliberately omits `PrivateDevices` (it would hide the device).
- `UMask=0077` in the service keeps runtime files private.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The build script MUST produce `dist/vibetool_<version>_all.deb` with
  `dpkg-deb --root-owner-group` and a staged directory removed on all exits.
- **FR-002**: The package MUST contain: `vibetool/*.py` under `/usr/lib/vibetool`, `web/` assets, the
  `vibetool*` wrappers in `/usr/bin`, the user unit, desktop entries, autostart entry, udev rule,
  `modules-load.d` config, `postinst`, and docs plus `copyright`.
- **FR-003**: `Depends` MUST list `python3 (>= 3.8)`, `python3-gi`, `gir1.2-gtk-3.0`,
  `libgtk-3-bin`, `pulseaudio-utils`, `wmctrl`, `x11-utils`, `xdg-utils`, `udev`, `systemd`, `kmod`
  and `adduser`; `Recommends` MUST list `gnome-terminal`.
- **FR-004**: The udev rule MUST grant `uaccess` on input/hidraw for `fff1:00dd` and put
  `/dev/uinput` in group `vibetool-input` with mode `0660`.
- **FR-005**: `postinst` MUST create the group idempotently, load `uinput`, reload udev and print
  the group hint.
- **FR-006**: The user unit MUST start `/usr/bin/vibetool`, load an optional `EnvironmentFile`,
  restart on failure with a 3 s delay, stop within 12 s, and set `UMask=0077`.
- **FR-007**: The autostart entry MUST run `vibetool-session` (imports session env, starts the unit).
- **FR-008**: The menu entry MUST run `vibetool-open` and be categorized as settings.
- **FR-009**: CI MUST test Python on Ubuntu 20.04, 22.04 and 24.04 and build the `.deb` in each.
- **FR-010**: CI MUST test the web model and syntax-check every browser module under Node 22.
- **FR-011**: Optional voice units and wrappers MUST be installed but MUST NOT be enabled by
  default.
- **FR-012**: The build MUST NOT depend on network access or pip.

### Key Entities

- **Package**: `vibetool` version from `vibetool/__init__.py`, architecture `all`.
- **Unit**: `vibetool.service` (user), plus optional `vibetool-voice.target` and its services.
- **Wrappers**: `vibetool`, `vibetool-open`, `vibetool-session`, `vibetool-voice`, `vibetool-vinput`,
  `vibetool-vinput-gui`, `vibetool-codex`, `vibetool-claude`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: `sh scripts/build-deb.sh` produces a package on a clean Ubuntu container (CI).
- **SC-002**: `dpkg-deb -c` lists sources, web assets, wrappers, units, rule and docs.
- **SC-003**: Installing the package creates no root-owned user state and does not enable the
  optional voice units.
- **SC-004**: After installation, `systemctl --user start vibetool` runs the daemon with `uinput`
  access for a member of `vibetool-input`.
- **SC-005**: CI fails on any Python test failure, `.deb` build failure or frontend syntax error.
- **SC-006**: The same package installs and runs on all three supported Ubuntu releases.

## Assumptions

- Debian/Ubuntu is the only packaged target; other distributions build from source.
- No `pyproject.toml`/pip packaging exists by design (Principle I); the `.deb` is the distribution
  unit.
- The optional fcitx5 stack depends on external Flatpak or distro packages that are documented, not
  bundled.
- Release automation exists in `release.yml`; its exact triggers are owned by the workflow, not
  this spec.
