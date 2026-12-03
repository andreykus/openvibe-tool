# Feature Specification: Install Hardening

**Feature Branch**: `main` (implemented; retro-spec)

**Created**: 2026-12-02

**Status**: implemented

**Input**: Reverse-engineered from `packaging/`, `scripts/build-deb.sh`, `vibetool/__init__.py`
after the 0.2.0 → 0.3.2 release cycle.

## Why this exists

The first package required `usermod`, a relogin, and a working `pulseaudio-utils`; on Ubuntu 24.10
the dependency could not be satisfied and `apt-get install -f` removed the package entirely. A
desktop driver must install with one command and start working.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - One command, no relogin (Priority: P1)

The user installs the `.deb`; device and virtual-input access are already granted.

**Independent Test**: install on a clean session, press a key and dictate without logging out.

**Acceptance Scenarios**:

1. **Given** the package installed, **When** the AU05 is attached, **Then** udev grants `uaccess` on
   its input/hidraw nodes with no group change.
2. **Given** the package installed, **When** `postinst` runs, **Then** `/dev/uinput` carries
   `TAG+="uaccess"` and an ACL for the installing user.
3. **Given** a session where logind is absent, **When** the rule applies, **Then** the
   `vibetool-input` group remains as a fallback.

### User Story 2 - Installation cannot be blocked by optional tools (Priority: P1)

`pulseaudio-utils`, `wmctrl` and `gnome-terminal` are conveniences; their absence must not prevent
installation.

**Independent Test**: build and install on a system where `pulseaudio-utils` is uninstallable.

**Acceptance Scenarios**:

1. **Given** an uninstallable `pulseaudio-utils`, **When** the package is installed, **Then**
   installation succeeds and the missing recorder is reported in capabilities.
2. **Given** `Recommends` satisfied, **When** the package installs, **Then** `wmctrl` and a recorder
   are pulled in when available.
3. **Given** `Depends`, **When** reviewed, **Then** only libraries and system integration remain.

### User Story 3 - Voice works without PulseAudio utilities (Priority: P1)

Recording falls back to PipeWire (`pw-record`).

**Independent Test**: install on 24.10 without `parec`, record and transcribe.

**Acceptance Scenarios**:

1. **Given** no `parec`, **When** the user holds the voice key, **Then** `pw-record` captures audio
   and the result appears.
2. **Given** the diagnostics, **When** queried, **Then** `recorder` names the tool in use.

### User Story 4 - Version and state are visible (Priority: P2)

The package reports its version and the daemon states the URL on start.

**Independent Test**: `vibetool --version`, `dpkg -l vibetool`, journal line on start.

**Acceptance Scenarios**:

1. **Given** the installed package, **When** `vibetool --version` runs, **Then** it matches the
   package version.
2. **Given** the service starts, **When** the journal is read, **Then** it prints
   `VibeTool <version>: http://127.0.0.1:8765`.

### Edge Cases

- A repository version skew must not make `apt` remove the package (no `--force-depends` path is
  recommended to users).
- `postinst` is idempotent: reinstall neither duplicates the group nor the ACL.
- The rule applies before seat ACLs are finalized (`70-` prefix).
- The unit stays a user unit; root is never required at runtime.

## Requirements *(mandatory)*

- **FR-001**: The udev rule MUST grant `uaccess` to AU05 input/hidraw and to `/dev/uinput`, keeping
  the `vibetool-input` group as fallback.
- **FR-002**: `postinst` MUST load `uinput`, reload rules, grant an ACL to `SUDO_USER` and MUST NOT
  instruct the user to run `usermod` or relogin.
- **FR-003**: `Depends` MUST contain only libraries and system integration; optional tools MUST be
  `Recommends`, with `pulseaudio-utils | pipewire-bin` as one alternative.
- **FR-004**: The package MUST ship the locale catalogs and fail the build when they are missing.
- **FR-005**: The build MUST refuse to package without `locales/`.
- **FR-006**: Version MUST come from `vibetool/__init__.py` and be printed by the CLI and the service
  banner.
- **FR-007**: Packaging tests MUST assert the uaccess rule and the absence of relogin instructions.

## Success Criteria *(mandatory)*

- **SC-001**: Installation completes on a stock Ubuntu without manual grouping or relogin.
- **SC-002**: A missing `pulseaudio-utils` leaves the driver functional and reports the gap.
- **SC-003**: `packaging/70-vibetool.rules` contains `uaccess` for `uinput` (tested).
- **SC-004**: `postinst` contains no `usermod`/relogin text (tested).
- **SC-005**: The installed version equals the built version.

## Assumptions

- `setfacl` is present on supported Ubuntu releases (it is part of `acl`, installed by default).
- `uaccess` requires an active seat; headless/SSH sessions fall back to the group.
- Optional tools are installed by users who need the corresponding feature (voice, X11 focus).
