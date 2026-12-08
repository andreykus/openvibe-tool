"""Install the OpenCode parts next to the user's own plugins."""
import json
import os
import shutil
from pathlib import Path

NAME = "vibetool-voice"
TARGETS = ("both", "desktop", "console")
FILES = {"desktop": ("gui.cjs",), "console": ("tui.tsx",)}
EXPORTS = {"desktop": {"./gui-experimental": "./gui.cjs"}, "console": {"./tui": "./tui.tsx"}}
CLI_ENTRY = "./plugins/" + NAME


def source_dir():
    """The shipped plugin directory: the checkout's contrib/ or the package's copy."""
    here = Path(__file__).resolve().parent.parent
    for candidate in (here / "contrib" / "opencode-vibetool-voice",
                      Path("/usr/lib/vibetool/contrib/opencode-vibetool-voice")):
        if (candidate / "package.json").is_file():
            return candidate
    raise FileNotFoundError("The OpenCode plugin files are not installed")


def config_dir():
    base = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
    return base / "opencode"


def target_dir():
    return config_dir() / "plugins" / NAME


def cli_config():
    return config_dir() / "cli.json"


def parts(target="both"):
    """Plugin files and exports for one install target."""
    if target not in TARGETS:
        raise ValueError("Unknown OpenCode install target: %s" % target)
    kinds = ("desktop", "console") if target == "both" else (target,)
    files = [name for kind in kinds for name in FILES[kind]]
    exports = {}
    for kind in kinds:
        exports.update(EXPORTS[kind])
    return files, exports


def installed():
    return (target_dir() / "package.json").is_file()


def _register_cli():
    """Add the TUI-only package to cli.json; leave an invalid file untouched."""
    path = cli_config()
    data = {}
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise ValueError("cli.json is not valid JSON, the plugin is installed but not registered") from exc
        if not isinstance(data, dict):
            raise ValueError("cli.json is not a JSON object, the plugin is installed but not registered")
    plugins = data.get("plugins")
    if plugins is None:
        plugins = data["plugins"] = []
    if not isinstance(plugins, list):
        raise ValueError("cli.json has no plugins list, the plugin is installed but not registered")
    registered = any((item == CLI_ENTRY) or (isinstance(item, dict) and item.get("package") == CLI_ENTRY)
                     for item in plugins)
    if registered:
        return False
    plugins.append(CLI_ENTRY)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return True


def _unregister_cli():
    path = cli_config()
    if not path.is_file():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return False
    plugins = data.get("plugins") if isinstance(data, dict) else None
    if not isinstance(plugins, list):
        return False
    remaining = [item for item in plugins
                 if not (item == CLI_ENTRY
                         or (isinstance(item, dict) and item.get("package") == CLI_ENTRY))]
    if len(remaining) == len(plugins):
        return False
    if remaining:
        data["plugins"] = remaining
    else:
        data.pop("plugins", None)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return True


def install(target="both"):
    """Write only the files the chosen client needs.

    Returns ``(directory, warning)``; the warning is set when the files were written but
    ``cli.json`` could not be updated, so the caller can tell the user instead of failing.
    """
    source, destination = source_dir(), target_dir()
    files, exports = parts(target)
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)
    manifest = json.loads((source / "package.json").read_text(encoding="utf-8"))
    manifest["exports"] = exports
    manifest["files"] = files
    for name in files:
        shutil.copyfile(source / name, destination / name)
    (destination / "package.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    warning = None
    if target == "console":
        try:
            _register_cli()
        except ValueError as exc:
            warning = str(exc)
    else:
        # A desktop-only or combined install must not leave a TUI-only registration behind.
        _unregister_cli()
    return destination, warning


def uninstall():
    target = target_dir()
    removed = target.exists()
    if removed:
        shutil.rmtree(target)
    _unregister_cli()
    return removed
