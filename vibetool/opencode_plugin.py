"""Install the OpenCode Desktop composer pill next to the user's own plugins."""
import os
import shutil
from pathlib import Path

NAME = "vibetool-voice"


def source_dir():
    """The shipped plugin directory: the checkout's contrib/ or the package's copy."""
    here = Path(__file__).resolve().parent.parent
    for candidate in (here / "contrib" / "opencode-vibetool-voice",
                      Path("/usr/lib/vibetool/contrib/opencode-vibetool-voice")):
        if (candidate / "package.json").is_file():
            return candidate
    raise FileNotFoundError("The OpenCode plugin files are not installed")


def target_dir():
    base = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
    return base / "opencode" / "plugins" / NAME


def installed():
    return (target_dir() / "package.json").is_file()


def install():
    source, target = source_dir(), target_dir()
    if target.exists():
        shutil.rmtree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target)
    return target


def uninstall():
    target = target_dir()
    removed = target.exists()
    if removed:
        shutil.rmtree(target)
    return removed
