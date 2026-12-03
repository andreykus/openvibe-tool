# Tasks: Install Hardening

**Feature**: `specs/004-install-hardening/` | **Status**: implemented (retro-spec)

- [X] T001 udev `uaccess` on AU05 input/hidraw and `/dev/uinput`
- [X] T002 `postinst` ACL for `SUDO_USER`, no relogin/`usermod` guidance
- [X] T003 Optional tools moved to `Recommends` (`pulseaudio-utils | pipewire-bin`, `wmctrl`, `gnome-terminal`)
- [X] T004 Locale catalogs shipped, build fails without them
- [X] T005 Version reported by CLI and service banner
- [X] T006 Packaging tests (rule contents, no relogin text)
