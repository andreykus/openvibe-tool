"""One-time migration from the former ``vibekey`` names.

The product and the Debian package are now VibeTool / ``vibetool``.  Existing
installations keep their configuration and downloaded models: on first start
the old directories are moved to the new names and paths inside the saved
configuration are rewritten.  Nothing is deleted when both locations exist.
"""
import json
import os
import shutil
from pathlib import Path

LEGACY = "vibekey"
CURRENT = "vibetool"


def _move(old, new):
    """Move a directory once; never overwrite an existing new directory."""
    if not old.exists() or new.exists():
        return False
    new.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.rename(old, new)
    except OSError:
        shutil.copytree(old, new)
        shutil.rmtree(old, ignore_errors=True)
    return True


def _rewrite_config(path):
    """Point model and executable paths inside the saved JSON at the new root."""
    if not path.is_file():
        return
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return
    updated = text.replace(LEGACY, CURRENT)
    if updated == text:
        return
    try:
        json.loads(updated)
    except ValueError:
        return
    path.write_text(updated, encoding="utf-8")


def migrate_legacy():
    """Move legacy config, data and the OpenCode plugin to the new names."""
    config_home = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    data_home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")

    config_moved = _move(config_home / LEGACY, config_home / CURRENT)
    data_moved = _move(data_home / LEGACY, data_home / CURRENT)
    _move(config_home / (LEGACY + "-desktop"), config_home / (CURRENT + "-desktop"))
    _move(config_home / "opencode" / "plugins" / (LEGACY + "-voice"),
          config_home / "opencode" / "plugins" / (CURRENT + "-voice"))

    if config_moved or data_moved:
        _rewrite_config(config_home / CURRENT / "config.json")
