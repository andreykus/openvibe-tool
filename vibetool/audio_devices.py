"""PulseAudio-compatible device discovery and level probing.

The call recorder needs two things the dictaphone does not: the system output
(``<sink>.monitor``) and the user's choice of microphone and output.  This module
is the only place that talks to ``pactl``/``parec``; it is a leaf like
``voice.py`` and never imports the runtime.

Native ``pw-record --target <sink>`` cannot be used: PipeWire silently links it
to the default source.  Monitor capture works through the PulseAudio protocol,
so this module requires ``pactl`` and ``parec`` (``pulseaudio-utils``).
"""
import array
import json
import math
import shutil
import subprocess

from .i18n import t

RATE = 16000
CHANNELS = 1
SILENCE_DBFS = -50.0


def available():
    """True when both the PulseAudio server tools and a recorder exist."""
    return bool(shutil.which("pactl")) and bool(shutil.which("parec"))


def _run(argv, timeout=3):
    return subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          timeout=timeout, text=True, encoding="utf-8", errors="replace")


def _pactl(*args):
    return _run(["pactl", *args])


def default_source():
    try:
        return _pactl("get-default-source").stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def default_sink():
    try:
        return _pactl("get-default-sink").stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _short(kind):
    """``pactl list short sources|sinks`` -> names and states."""
    items = []
    try:
        output = _pactl("list", "short", kind).stdout
    except (OSError, subprocess.SubprocessError):
        return items
    for line in output.splitlines():
        fields = line.split("\t")
        if len(fields) < 2 or not fields[1]:
            continue
        items.append({"name": fields[1], "state": fields[4] if len(fields) > 4 else ""})
    return items


def _descriptions(kind):
    """``pactl list sources|sinks`` -> name to human readable description."""
    result = {}
    try:
        output = _pactl("list", kind).stdout
    except (OSError, subprocess.SubprocessError):
        return result
    name = description = ""
    for line in output.splitlines() + [""]:
        stripped = line.strip()
        if stripped.startswith("Name:"):
            name = stripped[5:].strip()
        elif stripped.startswith("Description:"):
            description = stripped[12:].strip()
        elif not stripped:
            if name:
                result[name] = description or name
            name = description = ""
    return result


def _pw_dump(kind):
    """Fallback discovery for a PulseAudio-less graph."""
    items = []
    if not shutil.which("pw-dump"):
        return items
    try:
        nodes = json.loads(_run(["pw-dump"], timeout=2).stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return items
    wanted = "Audio/Source" if kind == "sources" else "Audio/Sink"
    for node in nodes if isinstance(nodes, list) else []:
        props = (node.get("info") or {}).get("props") or {}
        if props.get("media.class") != wanted:
            continue
        name = props.get("node.name") or ""
        if not name:
            continue
        items.append({"name": name, "state": "",
                      "description": props.get("node.description") or name})
    return items


def _collect(kind):
    descriptions = _descriptions(kind)
    items = [{"name": item["name"], "description": descriptions.get(item["name"], item["name"]),
              "state": item["state"]} for item in _short(kind)]
    if not items:
        items = _pw_dump(kind)
    return items


def devices():
    """Sources and sinks with the fields the UI and the probe need."""
    kind_suffix = ".monitor"
    default_in = default_source()
    default_out = default_sink()
    sources = []
    for item in _collect("sources"):
        sources.append({
            "name": item["name"], "description": item["description"], "kind": "source",
            "is_monitor": item["name"].endswith(kind_suffix),
            "is_default": item["name"] == default_in, "available": True,
        })
    sinks = []
    for item in _collect("sinks"):
        sinks.append({
            "name": item["name"], "description": item["description"], "kind": "sink",
            "is_monitor": False, "is_default": item["name"] == default_out, "available": True,
        })
    return {"sources": sources, "sinks": sinks}


def description_of(name, kind=None):
    for side, items in (("sources", devices()["sources"]), ("sinks", devices()["sinks"])):
        if kind and side != kind:
            continue
        for item in items:
            if item["name"] == name:
                return item["description"]
    return name


def resolve(settings):
    """Resolve configured or default devices into concrete capture targets."""
    sink = settings.get("sink") or default_sink()
    if not sink:
        raise ValueError(t("msg.callrec.no_output"))
    source = settings.get("source") or default_source()
    if not source:
        raise ValueError(t("msg.callrec.no_input"))
    monitor = sink + ".monitor"
    return {
        "mic": {"name": source, "description": description_of(source, "sources"),
                "default": not settings.get("source")},
        "system": {"name": monitor, "description": "Monitor of " + description_of(sink, "sinks"),
                   "default": not settings.get("sink"), "sink": sink, "monitor": monitor},
    }


def recorder_argv(device):
    argv = ["parec", "--format=s16le", "--rate=%d" % RATE,
            "--channels=%d" % CHANNELS, "--latency-msec=50"]
    if device:
        argv.append("--device=" + device)
    return argv


def capture(device, seconds):
    """Record a short block for the probe; a timeout is a normal outcome."""
    try:
        result = subprocess.run(recorder_argv(device), stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=seconds)
        return result.stdout or b""
    except subprocess.TimeoutExpired as exc:
        return exc.output or b""
    except OSError:
        return b""


def level_dbfs(data):
    """Peak level of s16le mono samples in dBFS, or None when there is no data."""
    usable = len(data) - len(data) % 2
    if usable < 2:
        return None
    samples = array.array("h")
    samples.frombytes(data[:usable])
    peak = max(max(samples), -min(samples))
    if peak <= 0:
        return None
    return round(20 * math.log10(peak / 32768.0), 1)


def _side(data):
    level = level_dbfs(data)
    ok = level is not None and level > SILENCE_DBFS
    return {"level_dbfs": level, "ok": ok, "reason": "" if ok else "silent"}


def _alternatives(kind, chosen):
    default = default_source() if kind == "sources" else default_sink()
    items = _collect(kind)
    ordered = []
    for item in items:
        if item["name"] == chosen:
            continue
        if kind == "sources" and item["name"].endswith(".monitor"):
            continue
        item = dict(item, preferred=item["name"] == default or "AU05" in item["description"].upper())
        ordered.append(item)
    ordered.sort(key=lambda item: not item["preferred"])
    return ordered[:2]


def probe(source, sink, seconds=1.5, alternative_seconds=1.0):
    """Short on-demand check of both selected sources, with a replacement hint."""
    if not available():
        raise ValueError(t("msg.callrec.unavailable"))
    resolved = resolve({"source": source, "sink": sink})
    mic_data = capture(resolved["mic"]["name"], seconds)
    system_data = capture(resolved["system"]["monitor"], seconds)
    result = {"duration_ms": int(seconds * 1000), "mic": _side(mic_data),
              "system": _side(system_data), "suggestions": []}
    for side, kind, chosen in (("mic", "sources", resolved["mic"]["name"]),
                               ("system", "sinks", resolved["system"]["sink"])):
        if result[side]["ok"]:
            continue
        for candidate in _alternatives(kind, chosen):
            device = candidate["name"] if kind == "sources" else candidate["name"] + ".monitor"
            level = level_dbfs(capture(device, alternative_seconds))
            if level is None or level <= SILENCE_DBFS:
                continue
            result["suggestions"].append({
                "kind": "source" if kind == "sources" else "sink",
                "name": candidate["name"], "description": candidate["description"],
                "level_dbfs": level,
            })
            break
    return result
