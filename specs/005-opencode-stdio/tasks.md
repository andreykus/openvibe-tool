# Tasks: OpenCode stdio Bridge

**Status**: implemented

- [X] T001 [US1] Add the `exec` action type to `vibetool/config.py` (argv, payload, timeout_s)
- [X] T002 [US1] Implement `_exec()` in `vibetool/actions.py` (stdin payload, stdout cap, timeout)
- [X] T003 [US1] Report failures as `Action failed (<type>)` in `vibetool/actions.py`
- [X] T004 [US1] Mirror `exec` validation in `web/model.mjs`
- [X] T005 [US1] Add editor fields and palette entry in `web/editors.mjs`, `web/app.js`
- [X] T006 [US2] Implement `scripts/opencode-ctl.py` (session.new/list/compact)
- [X] T007 [US2] Ship the helper from `scripts/build-deb.sh`
- [X] T008 [P] Tests: stub round-trip, non-zero, timeout, oversize, payload, simulation in `tests/test_exec.py`
- [X] T009 [P] Tests: helper mapping with a fake `opencode` binary in `tests/test_exec.py`
- [X] T010 Document the action and helper in `README.md`
