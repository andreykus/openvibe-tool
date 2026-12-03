"""Launch CLI tools in GNOME Terminal windows with stable per-window roles."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import urllib.request
import sys
from .i18n import t

TOOLS = {"codex": ("Codex CLI", "vibetool-codex"),
         "claude": ("Claude Code", "vibetool-claude"),
         "opencode": ("OpenCode", "vibetool-opencode"),
         "opencode-desktop": ("OpenCode Desktop", "vibetool-opencode-desktop")}

DESKTOP_BINARIES = ("ai.opencode", "/opt/OpenCode/ai.opencode")


PROFILE_FOR_TOOL = {
    "codex": "codex-cli",
    "claude": "claude-code",
    "opencode": "opencode",
    "opencode-desktop": "opencode-desktop",
}


def activate_profile(profile_id, port=8765):
    """Ask a running daemon to switch to this tool's profile (best effort)."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/state" % port, timeout=1) as response:
            token = json.loads(response.read().decode("utf-8")).get("token", "")
        request = urllib.request.Request(
            "http://127.0.0.1:%d/api/profile" % port,
            data=json.dumps({"id": profile_id}).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-VibeTool-Token": token},
            method="POST")
        urllib.request.urlopen(request, timeout=1).read()
    except (OSError, ValueError):
        pass  # daemon not running or port closed; the launch still proceeds


def executable(tool):
    if tool not in TOOLS:
        raise ValueError("Unknown CLI tool")
    found = shutil.which(tool)
    if found:
        return found
    for directory in (".opencode/bin", ".local/bin", ".npm-global/bin", ".cargo/bin"):
        path = Path.home() / directory / tool
        if path.is_file() and os.access(str(path), os.X_OK):
            return str(path)
    return None


def desktop_executable():
    """Locate the OpenCode desktop binary, wherever it was installed."""
    for candidate in DESKTOP_BINARIES:
        found = shutil.which(candidate) if "/" not in candidate else (
            candidate if os.access(candidate, os.X_OK) else None)
        if found:
            return found
    return None


def launch_desktop(args=()):
    command = desktop_executable()
    if not command:
        raise ValueError(t("err.cli.desktop_missing"))
    subprocess.Popen([command] + list(args), stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)


def launch(tool, args=(), directory=None):
    if tool == "opencode-desktop":
        activate_profile(PROFILE_FOR_TOOL.get(tool, ""))
        launch_desktop(args)
        return
    command = executable(tool)
    activate_profile(PROFILE_FOR_TOOL.get(tool, ""))
    terminal = shutil.which("gnome-terminal")
    if not command or not terminal:
        raise ValueError(t("err.cli.missing_tools"))
    name, role = TOOLS[tool]
    # Role belongs to the window and survives the CLI changing its title.
    try:
        subprocess.run([terminal, "--window", "--role=" + role, "--title=" + name,
                      "--working-directory=" + str(directory or Path.home()), "--", command] + list(args),
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=3, check=True)
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
        raise ValueError(t("err.cli.launch")) from exc


if __name__ == "__main__":
    try:
        launch(sys.argv[1], sys.argv[2:], Path.cwd())
    except (IndexError, ValueError, OSError) as exc:
        raise SystemExit(str(exc))
