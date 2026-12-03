# Tasks: Packaging & CI

**Feature**: `specs/packaging-install/` | **Status**: migrated — `[x]` means "present in code".

## Path Conventions

- Source: `scripts/build-deb.sh`, `packaging/`, `.github/workflows/`
- Tests: CI runs; no unit tests target packaging

## Phase 1: Build script

- [x] T001 Resolve the repository root independent of the caller's working directory
- [x] T002 Read the version from `vibetool/__init__.py`
- [x] T003 Create and clean the staging directory with a `trap`
- [x] T004 Copy `vibetool/*.py`, `web/` assets and the `vibetool*` wrappers
- [x] T005 Install the user unit, desktop entries, autostart entry, udev rule, modules-load config and `postinst`
- [x] T006 Install README, docs and `copyright`
- [x] T007 Write `DEBIAN/control` with the documented `Depends`/`Recommends`
- [x] T008 Build with `dpkg-deb --root-owner-group` into `dist/`

## Phase 2: System integration

- [x] T009 Write `70-vibetool.rules` (`uaccess` on input/hidraw, `vibetool-input` on `/dev/uinput`)
- [x] T010 Implement `postinst`: create group, `modprobe uinput`, reload rules, print the usermod hint
- [x] T011 Write `vibetool.service` (user unit, optional EnvironmentFile, restart policy, `UMask=0077`)
- [x] T012 Implement `vibetool-session` (import session env, start the unit)
- [x] T013 Implement `vibetool-open` and the desktop entries (UI, Codex, Claude)
- [x] T014 Ship the optional fcitx5/pipewire units and `vibetool-voice` wrapper without enabling them
- [x] T015 Ship `modules-load.d/vibetool.conf` for `uinput`

## Phase 3: CI

- [x] T016 Add the Python job with the 20.04/22.04/24.04 container matrix
- [x] T017 Run `python3 -m unittest discover -s tests -v` in each container
- [x] T018 Build the `.deb` in each container
- [x] T019 Add the frontend job (Node 22) running `node --test tests/model.test.mjs`
- [x] T020 Syntax-check `web/app.js` and every `web/*.mjs`
- [x] T021 Add a release workflow producing the package artifact

## Gaps (not covered — tracked for follow-up)

- [ ] T022 [US1] Add an install smoke job: `apt install ./dist/*.deb`, `systemctl --user is-enabled vibetool`, remove again
- [ ] T023 [US2] Assert udev rule ordering/contents in CI (`udevadm test` or a rule lint)
- [ ] T024 [US3] `systemd-analyze verify` on the user and optional voice units
- [ ] T025 [US4] Wire `tests/browser-smoke.mjs` into CI with a Chrome install step
- [ ] T026 [US1] Check that no pip/network step sneaks into the build (`grep` guard in CI)
- [ ] T027 [US5] Test `release.yml` on a pre-release tag

## Dependencies & Execution Order

T022 is the highest-value gap (build ≠ install), and T024 is nearly free (`systemd-analyze verify`).
T025 depends on the browser smoke test being stable in a container.

## Notes

- Nothing here was written by the migration.
- CI currently proves that the code passes tests and the package builds; it does not prove the
  package installs and starts, which is why Principle V is only partially satisfied for this
  feature.
