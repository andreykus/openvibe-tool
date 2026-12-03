#!/usr/bin/env python3
"""stdio bridge: one JSON request in, one JSON reply out.

The deck runs this through an `exec` action, so no port, token or focus is needed.
Operations map onto the running OpenCode server via its own CLI.
"""
import json
import os
import shutil
import subprocess
import sys
from urllib.parse import quote

OPERATIONS = {
    "session.new": ("POST", "/api/session"),
    "session.list": ("GET", "/api/session"),
}


def find_opencode():
    """The user service PATH lacks ~/.opencode/bin, so look where the installers put it."""
    found = shutil.which("opencode")
    if found:
        return found
    home = os.environ.get("HOME", "")
    for candidate in (os.path.join(home, ".opencode", "bin", "opencode"),
                      "/usr/local/bin/opencode", "/usr/bin/opencode"):
        if os.access(candidate, os.X_OK):
            return candidate
    return None


def newest_session():
    code, output = run([find_opencode() or "opencode", "api", "GET", "/api/session"])
    if code or not output or output[0] != "{":
        return None
    try:
        data = json.loads(output).get("data", [])
        key = lambda s: (s.get("time") or {}).get("updated") or (s.get("time") or {}).get("created") or 0
        return max(data, key=key).get("id")
    except (ValueError, AttributeError, TypeError):
        return None


def payload_entries(payload):
    if isinstance(payload, dict):
        payload = payload.get("data")
    if not isinstance(payload, list):
        return []
    return [item for item in payload if isinstance(item, dict)]


def api_json(opencode, path):
    code, output = run([opencode, "api", "GET", path])
    if code or not output or output[0] not in "{[":
        return None
    try:
        return json.loads(output)
    except ValueError:
        return None


def active_directory(opencode):
    """The project the desktop window is on, else the folder of the newest session."""
    projects = payload_entries(api_json(opencode, "/api/project"))
    try:
        active = max(projects, key=lambda item: (item.get("time") or {}).get("active") or 0)
        if active.get("canonical"):
            return active["canonical"]
    except (TypeError, ValueError):
        pass
    sessions = payload_entries(api_json(opencode, "/api/session"))
    try:
        newest = max(sessions, key=lambda item: (item.get("time") or {}).get("updated") or 0)
        return (newest.get("location") or {}).get("directory")
    except (TypeError, ValueError):
        return None


def open_new_session(directory):
    """`opencode://new-session` is the app's own command, independent of keyboard layout."""
    url = "opencode://new-session?directory=" + quote(directory, safe="")
    for opener, argv in (("xdg-open", ["xdg-open", url]),
                         ("gio", ["gio", "open", url])):
        if not shutil.which(opener):
            continue
        try:
            result = subprocess.run(argv, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if not result.returncode:
            return url
    return None


def run(argv):
    result = subprocess.run(argv, input=b"", stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, timeout=15)
    return result.returncode, result.stdout.decode("utf-8", "replace").strip()


def main():
    try:
        request = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        print(json.dumps({"ok": False, "error": "invalid json"}))
        return 2
    operation = request.get("op", "")
    if operation == "session.new-ui":
        directory = request.get("directory")
        if not directory:
            opencode = find_opencode()
            if not opencode:
                print(json.dumps({"ok": False, "error": "opencode not found"}))
                return 3
            directory = active_directory(opencode)
        if not isinstance(directory, str) or not directory.startswith("/") or \
                any(ord(char) < 32 or ord(char) == 127 for char in directory):
            print(json.dumps({"ok": False, "error": "no project directory"}))
            return 6
        url = open_new_session(directory)
        if not url:
            print(json.dumps({"ok": False, "error": "cannot open desktop app"}))
            return 7
        print(json.dumps({"ok": True, "op": operation, "output": url}))
        return 0
    if operation == "session.compact":
        session = request.get("id", "")
        if not session:
            # The deck does not know the routed session; the newest one is the active one.
            opencode = find_opencode()
            if not opencode:
                print(json.dumps({"ok": False, "error": "opencode not found"}))
                return 3
            session = newest_session()
            if not session:
                print(json.dumps({"ok": False, "error": "no session"}))
                return 6
        method, path = "POST", "/api/session/%s/compact" % session
    elif operation in OPERATIONS:
        method, path = OPERATIONS[operation]
    else:
        print(json.dumps({"ok": False, "error": "unknown operation"}))
        return 2
    opencode = find_opencode()
    if not opencode:
        print(json.dumps({"ok": False, "error": "opencode not found"}))
        return 3
    try:
        argv = [opencode, "api", method, path]
        if operation == "session.compact":
            # The compact endpoint decodes a JSON object; an empty body is a 400.
            argv += ["-d", "{}"]
        code, output = run(argv)
    except (OSError, subprocess.TimeoutExpired):
        print(json.dumps({"ok": False, "error": "opencode api failed"}))
        return 4
    if code:
        print(json.dumps({"ok": False, "error": "opencode api exited %d" % code}))
        return code
    if not output or output[0] not in "{[":
        # A wrong path returns the web UI; never pass that off as success.
        print(json.dumps({"ok": False, "error": "unexpected response"}))
        return 5
    print(json.dumps({"ok": True, "op": operation, "output": output[:4096]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
