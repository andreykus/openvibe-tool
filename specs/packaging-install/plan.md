# Implementation Plan: Packaging & CI

**Branch**: `main` (migrated) | **Date**: 2026-12-02 | **Spec**: `specs/packaging-install/spec.md`

**Input**: Existing implementation in `packaging/`, `scripts/build-deb.sh`,
`.github/workflows/check.yml`, reverse-engineered.

## Summary

No build system, no pip metadata: a shell script stages a Debian package from the working tree and
calls `dpkg-deb`. System integration is expressed as files copied into the package (systemd user
unit, autostart entry, desktop entry, udev rule, modules-load config, postinst). CI reproduces this
on three Ubuntu releases and syntax-checks the browser code under Node.

## Technical Context

**Language/Version**: POSIX shell, Debian packaging; CI on GitHub Actions

**Primary Dependencies**: `dpkg-deb`, `dpkg-dev`, `python3`, `node` (CI only). No network at build
time; no pip.

**Storage**: none by the build itself; `dist/` holds the artifact.

**Testing**: CI matrix (unit tests + build), frontend job (`node --test`, `node --check`).

**Target Platform**: Ubuntu 20.04/22.04/24.04 (Debian-family).

**Constraints**: staging directory removed on all exits; version read from `vibetool/__init__.py`;
`--root-owner-group` for reproducibility.

**Scale/Scope**: `build-deb.sh` ~46 lines, 19 packaging files plus 7 optional voice units, one CI
workflow with two jobs.

## Constitution Check

*GATE: evaluated against v1.0.0.*

- **I. Standard Library Only** — PASS and enforced here: `Depends` lists system packages instead of
  pip dependencies.
- **II. Layered Device Pipeline** — N/A (packaging does not import code).
- **III. Single Config Schema** — N/A.
- **IV. Device Compatibility Evidence** — PASS: hardware write policy (`key_tables:
  unverified-disabled`, `studio_heartbeat: disabled`) is shipped as part of capabilities, and the
  udev rule reflects observed interface/permission needs.
- **V. Tests and Package Build** — **This feature is the build half of the gate.** CI runs tests and
  the builder on three releases.

## Project Structure

### Documentation (this feature)

```text
specs/packaging-install/
├── spec.md
├── plan.md
└── tasks.md
```

### Source Code (repository root)

```text
scripts/
└── build-deb.sh          # staging, control file, dpkg-deb

packaging/
├── vibetool              #  cd /usr/lib/vibetool && exec python3 -m vibetool "$@"
├── vibetool-session      # import session env, start the user unit
├── vibetool-open         # open the local UI
├── vibetool-voice        # fcitx5 stack wrapper (status/start/stop/offline/api)
├── vibetool-vinput*      # vinput helpers
├── vibetool-codex/-claude# CLI launchers
├── vibetool.service      # user unit
├── vibetool.desktop, vibetool-autostart.desktop, *-cli.desktop
├── 70-vibetool.rules     # udev: uaccess + vibetool-input group for uinput
├── vibetool.conf         # modules-load.d: uinput
├── postinst             # group, modprobe, udev reload
└── voice/               # optional fcitx5/pipewire units and target

.github/workflows/
├── check.yml            # python matrix + frontend job
└── release.yml          # release artifact
```

## Phase 1 — Staging (implemented)

1. Resolve the repo root independent of the caller's cwd; read the version via
   `python3 -c 'from vibetool import __version__'`.
2. Create a staging tree with `trap` cleanup, copying sources, web assets, wrappers, units,
   desktop entries, the udev rule, modules-load config, postinst and docs.

## Phase 2 — Package metadata (implemented)

3. Write `DEBIAN/control` with `Depends`/`Recommends`, the project description and `Architecture:
   all`.
4. Build with `dpkg-deb --root-owner-group --build` into `dist/`.

## Phase 3 — System integration (implemented)

5. `70-vibetool.rules`: `uaccess` on input/hidraw for `fff1:00dd`; `/dev/uinput` in
   `vibetool-input` mode `0660`.
6. `postinst`: create the group if missing, `modprobe uinput`, reload rules, print the usermod hint.
7. `vibetool.service`: user unit with optional `EnvironmentFile`, restart on failure, 12 s stop
   timeout, `UMask=0077`, no `PrivateDevices`.
8. `vibetool-session` + autostart entry: import `DISPLAY`/`WAYLAND_DISPLAY`/`XAUTHORITY`/
   `XDG_SESSION_TYPE`/`XDG_CURRENT_DESKTOP`, then start the unit.
9. Desktop entries for the UI, Codex and Claude presets.

## Phase 4 — CI (implemented)

10. `check.yml` Python job: matrix `ubuntu:20.04/22.04/24.04` containers, install `python3` and
    `dpkg-dev`, run `python3 -m unittest discover -s tests -v`, then `sh scripts/build-deb.sh`.
11. `check.yml` frontend job: Node 22, `node --test tests/model.test.mjs`, `node --check` for
    `web/app.js` and each `web/*.mjs`.
12. `release.yml`: attaches the built package to a release.

## Key Decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 | Hand-rolled `dpkg-deb` staging instead of debhelper | The tree is small and needs no build step; fewer moving parts on 20.04 |
| 2 | Depends on system packages, never pip | Enforces Principle I at install time |
| 3 | udev `70-` prefix | Must run before seat ACLs are finalized |
| 4 | Dedicated `vibetool-input` group for `/dev/uinput` | `uaccess` covers devices, not the virtual input node |
| 5 | Optional voice stack not enabled by default | fcitx5/vinput are user choices; enabling them could surprise users |
| 6 | User unit, never a system unit | The daemon needs the desktop session and must not run as root |
| 7 | `EnvironmentFile=-%h/.config/vibetool/service.env` | Optional credentials/args without editing the unit |
| 8 | CI containers rather than three runners | Proves the supported release matrix cheaply |
| 9 | `--root-owner-group` | Reproducible artifact ownership |

## Complexity Tracking

| Item | Status | Notes |
|------|--------|-------|
| Install/uninstall cycle (apt install → service starts → remove) | **Untested** | CI builds the package but never installs it |
| udev rule application on real hardware | **Untested** | Requires a device and a login session |
| Optional voice units | **Untested** | Syntax only; not exercised |
| `release.yml` | **Untested** | Runs on tags only |
| Browser smoke test in CI | **Not wired** | Exists as an optional script |

No constitution violations. The main gap is that CI proves "it builds", not "it installs and runs";
`tasks.md` records that as the first follow-up.
