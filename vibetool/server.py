import hmac
import json
import mimetypes
import queue
import re
import secrets
import socket
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from .i18n import t

WEB = Path(__file__).resolve().parent.parent / "web"


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, runtime, port=8765):
        super().__init__(("127.0.0.1", port), Handler)
        self.runtime = runtime
        self.token = secrets.token_urlsafe(32)
        self.allowed_hosts = {"127.0.0.1:%d" % self.server_port, "localhost:%d" % self.server_port}
        self.allowed_origins = {"http://" + host for host in self.allowed_hosts}


def localize(value):
    """Resolve preset.* keys inside a preset payload."""
    if isinstance(value, str):
        return t(value) if value.startswith("preset.") else value
    if isinstance(value, list):
        return [localize(item) for item in value]
    if isinstance(value, dict):
        return {key: localize(item) for key, item in value.items()}
    return value


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass  # No text, secrets or query strings in logs.

    def _send(self, status, body, content_type="application/json; charset=utf-8", extra_headers=None):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; script-src 'self'; style-src 'self'; "
                         "connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path, content_type, download=None, ranged=False):
        try:
            data = path.read_bytes()
        except OSError:
            self._send(404, {"error": "Not found"})
            return
        start, end, status = 0, len(data) - 1, 200
        if ranged and self.headers.get("Range"):
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers["Range"].strip())
            if match:
                if match.group(1):
                    start = int(match.group(1))
                    end = int(match.group(2)) if match.group(2) else end
                else:
                    start = max(0, len(data) - int(match.group(2) or 0))
                end = min(end, len(data) - 1)
                if start > end or start >= len(data):
                    self._send(416, {"error": "Range not satisfiable"}, extra_headers={
                        "Content-Range": "bytes */%d" % len(data)})
                    return
                status = 206
        body = data[start:end + 1]
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Accept-Ranges", "bytes" if ranged else "none")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if ranged:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, len(data)))
        if download:
            self.send_header("Content-Disposition", 'attachment; filename="%s"' % download)
        self.end_headers()
        self.wfile.write(body)

    def _host_only(self):
        """Read-only endpoints a desktop app may call: keep the Host check, skip the Origin one."""
        if self.headers.get("Host") not in self.server.allowed_hosts:
            self._send(403, {"error": "Invalid Host"})
            return False
        return True

    def _secure(self, write=False):
        if self.headers.get("Host") not in self.server.allowed_hosts:
            self._send(403, {"error": "Invalid Host"})
            return False
        origin = self.headers.get("Origin")
        if origin and origin not in self.server.allowed_origins:
            self._send(403, {"error": "Invalid Origin"})
            return False
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            self._send(403, {"error": "Cross-site access refused"})
            return False
        if write and not hmac.compare_digest(self.headers.get("X-VibeTool-Token", ""), self.server.token):
            self._send(403, {"error": "Missing write token"})
            return False
        return True

    def _body(self):
        if self.headers.get("Transfer-Encoding"):
            raise ValueError("Chunked requests are unsupported")
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Expected application/json")
        length = int(self.headers.get("Content-Length", "-1"))
        if not 0 <= length <= 1048576:
            raise ValueError("Request too large or missing length")
        self.connection.settimeout(5)
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise ValueError("Incomplete request")
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError("Expected JSON object")
        return value

    def do_GET(self):
        try:
            path = urlsplit(self.path).path
            if path == "/api/voice":
                # The OpenCode composer pill polls this from oc://renderer, a cross-origin
                # page; it may read the voice state and nothing else.
                runtime = self.server.runtime
                if self._host_only():
                    self._send(200, runtime.voice.snapshot(), extra_headers={
                        "Access-Control-Allow-Origin": "*",
                        "Access-Control-Allow-Methods": "GET",
                    })
                return
            if not self._secure():
                return
            runtime = self.server.runtime
            if path == "/api/applications":
                from .applications import applications
                self._send(200, {"applications": applications()})
                return
            if path == "/api/settings":
                from . import i18n
                settings = runtime.settings
                self._send(200, {
                    "language": i18n.current(),
                    "theme": settings.value.get("theme", "dark"),
                    "accent": settings.value.get("accent", "amber"),
                    "available": i18n.available(),
                    "source": "settings" if settings.path.exists() else "default",
                })
                return
            if path.startswith("/locales/"):
                from . import i18n
                name = path[len("/locales/"):]
                if not name.endswith(".json"):
                    self._send(404, {"error": "Not found"})
                    return
                language = name[:-len(".json")]
                directory = i18n.catalog_dir().resolve()
                resource = (directory / name).resolve()
                if (language not in i18n.available() + ["patterns"]
                        or directory not in resource.parents or not resource.is_file()):
                    self._send(404, {"error": "Not found"})
                    return
                self._send(200, resource.read_bytes(), "application/json; charset=utf-8")
                return
            if path == "/api/voice/models":
                from . import voice_install
                self._send(200, voice_install.status())
                return
            if path == "/api/voice/install":
                self._send(200, runtime.installer.snapshot())
                return
            if path == "/api/dictaphone":
                self._send(200, runtime.dictaphone.snapshot())
                return
            if path == "/api/recordings":
                self._send(200, {"recordings": runtime.dictaphone.recordings()})
                return
            match = re.fullmatch(r"/api/recordings/([^/]+)/(audio|text)", path)
            if match:
                recording_id, kind = match.groups()
                meta = runtime.dictaphone.get(recording_id)
                from .dictaphone import recordings_dir
                if kind == "audio":
                    self._send_file(recordings_dir() / (recording_id + ".wav"),
                                    "audio/wav", ranged=True)
                else:
                    name = re.sub(r"[^A-Za-z0-9._-]+", "_", meta.get("name", recording_id))[:80] or recording_id
                    text = (meta.get("transcript") or "").encode("utf-8")
                    self._send(200, text, "text/plain; charset=utf-8", extra_headers={
                        "Content-Disposition": 'attachment; filename="%s.txt"' % name})
                return
            if path == "/api/calls/state":
                self._send(200, runtime.callrec.snapshot())
                return
            if path == "/api/calls/devices":
                from . import audio_devices
                devices = audio_devices.devices()
                settings = runtime.store.value["callrec"]
                devices["selected"] = {"source": settings["source"], "sink": settings["sink"]}
                self._send(200, devices)
                return
            if path == "/api/calls":
                self._send(200, {"calls": runtime.callrec.calls()})
                return
            match = re.fullmatch(r"/api/calls/([^/]+)/(audio|text)", path)
            if match:
                call_id, kind = match.groups()
                meta = runtime.callrec.get(call_id)
                from .callrec import calls_dir
                if kind == "audio":
                    self._send_file(calls_dir() / (call_id + ".wav"), "audio/wav", ranged=True)
                else:
                    name = re.sub(r"[^A-Za-z0-9._-]+", "_", meta.get("name", call_id))[:80] or call_id
                    text = (meta.get("transcript") or "").encode("utf-8")
                    self._send(200, text, "text/plain; charset=utf-8", extra_headers={
                        "Content-Disposition": 'attachment; filename="%s.txt"' % name})
                return
            if path == "/api/state":
                self._send(200, dict(runtime.state(), token=self.server.token))
            elif path == "/api/windows":
                from .follow import windows
                try:
                    self._send(200, {"windows": windows()})
                except (ValueError, OSError, subprocess.TimeoutExpired):
                    self._send(400, {"error": t("msg.server.windows_unavailable")})
            elif path == "/api/presets":
                from .presets import presets
                self._send(200, localize(presets()))
            elif path == "/api/config":
                with runtime.lock:
                    self._send(200, runtime.store.value)
            elif path == "/api/capabilities":
                self._send(200, runtime.capabilities())
            elif path == "/api/events":
                self._events()
            elif path.startswith("/api/"):
                self._send(404, {"error": "Unknown API"})
            else:
                filename = "index.html" if path == "/" else path.lstrip("/")
                resource = (WEB / filename).resolve()
                if WEB.resolve() not in resource.parents or not resource.is_file():
                    self._send(404, {"error": "Not found"})
                    return
                mime = mimetypes.guess_type(str(resource))[0] or "application/octet-stream"
                self._send(200, resource.read_bytes(), mime + "; charset=utf-8")
        except (BrokenPipeError, ConnectionResetError, socket.timeout):
            self.close_connection = True

    def do_PUT(self):
        self._write("PUT")

    def do_POST(self):
        self._write("POST")

    def do_DELETE(self):
        self._write("DELETE")

    def do_PATCH(self):
        self._write("PATCH")

    def do_OPTIONS(self):
        path = urlsplit(self.path).path
        if path != "/api/focus" or not self._host_only():
            self._send(403, {"error": "Cross-origin request refused"})
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _write(self, method):
        try:
            path = urlsplit(self.path).path
            if method == "POST" and path == "/api/focus":
                # The desktop plugin reports its own window focus from oc://renderer.
                # This gates push-to-talk; it grants no device or configuration access.
                if not self._host_only():
                    return
                length = int(self.headers.get("Content-Length", "0") or 0)
                if not 0 < length <= 4096:
                    self._send(400, {"error": "Invalid focus report"})
                    return
                try:
                    value = json.loads(self.rfile.read(length))
                except ValueError:
                    value = None
                app = value.get("app") if isinstance(value, dict) else None
                focused = value.get("focused") if isinstance(value, dict) else None
                if not isinstance(app, str) or not app or len(app) > 64 or not isinstance(focused, bool):
                    self._send(400, {"error": "Invalid focus report"}, extra_headers={
                        "Access-Control-Allow-Origin": "*"})
                    return
                self.server.runtime.set_focus(app, focused)
                self._send(200, {"ok": True}, extra_headers={
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Methods": "POST",
                })
                return
            if method == "POST" and path == "/api/voice/claim":
                # One desktop window takes the transcript and brings the state back to idle.
                # The window id selects the focused client; legacy callers send no body.
                app = None
                length = int(self.headers.get("Content-Length", "0") or 0)
                if 0 < length <= 4096:
                    try:
                        value = json.loads(self.rfile.read(length))
                    except ValueError:
                        value = None
                    if isinstance(value, dict) and isinstance(value.get("app"), str) and 0 < len(value["app"]) <= 64:
                        app = value["app"]
                if self._host_only():
                    self._send(200, {"text": self.server.runtime.voice_claim(app)}, extra_headers={
                        "Access-Control-Allow-Origin": "*",
                        "Access-Control-Allow-Methods": "POST",
                    })
                return
            if not self._secure(write=True):
                self.close_connection = True
                return
            body = self._body()
            runtime = self.server.runtime
            payload = {"ok": True}
            if method == "PUT" and path == "/api/config":
                runtime.save(body)
            elif method == "PUT" and path == "/api/settings":
                from . import i18n
                if not body or set(body) - {"language", "theme", "accent"}:
                    raise ValueError("Invalid settings payload")
                if "language" in body:
                    payload = {"ok": True, "language": runtime.set_language(body["language"]),
                               "available": i18n.available()}
                if "theme" in body:
                    payload = {"ok": True, "theme": runtime.set_theme(body["theme"]),
                               "available": i18n.available()}
                if "accent" in body:
                    payload = {"ok": True, "accent": runtime.set_accent(body["accent"]),
                               "available": i18n.available()}
            elif method == "POST" and path == "/api/profile":
                profile_id = body.get("id")
                if not isinstance(profile_id, str):
                    raise ValueError("Invalid profile id")
                payload = {"ok": True, "profile": runtime.select_profile(profile_id,
                                                                        body.get("layer", 0))}
            elif method == "POST" and path == "/api/dictaphone":
                operation = body.get("operation", "toggle")
                if operation not in ("toggle", "start", "stop"):
                    raise ValueError("Unknown dictaphone operation")
                runtime.dictaphone_action(operation)
                payload = {"ok": True, "dictaphone": runtime.dictaphone.snapshot()}
            elif method == "POST" and re.fullmatch(r"/api/recordings/[^/]+/transcribe", path):
                recording_id = path.split("/")[3]
                payload = {"ok": True, "recording": runtime.dictaphone.retry(recording_id)}
            elif method == "PATCH" and re.fullmatch(r"/api/recordings/[^/]+", path):
                recording_id = path.split("/")[3]
                payload = {"ok": True, "recording": runtime.dictaphone.rename(
                    recording_id, body.get("name", ""))}
            elif method == "DELETE" and re.fullmatch(r"/api/recordings/[^/]+", path):
                recording_id = path.split("/")[3]
                payload = {"ok": True, "recording": runtime.dictaphone.delete(recording_id)}
            elif method == "POST" and path == "/api/calls":
                operation = body.get("operation", "toggle")
                if operation not in ("toggle", "start", "stop"):
                    raise ValueError("Unknown call operation")
                error = runtime.callrec_action(operation)
                if error:
                    raise ValueError(error)
                payload = {"ok": True, "call": runtime.callrec.snapshot()}
            elif method == "POST" and path == "/api/calls/probe":
                from . import audio_devices
                settings = runtime.store.value["callrec"]
                source = body.get("source", settings["source"])
                sink = body.get("sink", settings["sink"])
                if not isinstance(source, str) or not isinstance(sink, str):
                    raise ValueError("Invalid audio device")
                payload = {"ok": True, "probe": audio_devices.probe(source, sink)}
            elif method == "POST" and re.fullmatch(r"/api/calls/[^/]+/transcribe", path):
                call_id = path.split("/")[3]
                payload = {"ok": True, "call": runtime.callrec.retry(call_id)}
            elif method == "PATCH" and re.fullmatch(r"/api/calls/[^/]+", path):
                call_id = path.split("/")[3]
                payload = {"ok": True, "call": runtime.callrec.rename(call_id, body.get("name", ""))}
            elif method == "DELETE" and re.fullmatch(r"/api/calls/[^/]+", path):
                call_id = path.split("/")[3]
                payload = {"ok": True, "call": runtime.callrec.delete(call_id)}
            elif method == "POST" and path == "/api/preview":
                runtime.preview(body.get("seconds", 15))
            elif method == "POST" and path == "/api/cli/launch":
                from .cli_terminal import launch
                if runtime.simulate:
                    raise ValueError(t("err.server.cli_simulation"))
                launch(body.get("tool"))
            elif method == "POST" and path == "/api/device/status":
                runtime.read_device_status()
            elif method == "POST" and path == "/api/device/lighting":
                runtime.set_lighting(body.get("mode"), body.get("brightness"))
            elif method == "POST" and path == "/api/device/refresh":
                runtime.refresh_requested.set()
            elif method == "POST" and path == "/api/cancel":
                with runtime.lock:
                    runtime.cancel()
            elif method == "POST" and path == "/api/voice/install":
                model = body.get("model")
                if not isinstance(model, str):
                    raise ValueError("Invalid voice model")
                runtime.install_voice(model)
            elif method == "POST" and path == "/api/voice/test":
                operation = body.get("operation")
                if operation not in ("start", "stop", "confirm", "cancel"):
                    raise ValueError("Unknown voice operation")
                # An explicit voice test may access the microphone even in simulation.
                if operation == "start" and runtime.dictaphone.state == "recording":
                    raise ValueError(t("msg.dictaphone.busy"))
                getattr(runtime.voice, operation)()
            elif method == "POST" and path == "/api/simulate" and runtime.simulate:
                control = body.get("control")
                if type(body.get("pressed")) is not bool:
                    raise ValueError("pressed must be boolean")
                runtime.control_event(control, body["pressed"], control in ("cw", "ccw"))
            else:
                self._send(404, {"error": "Unknown API"})
                return
            self._send(200, payload)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            self.close_connection = True
            self._send(400, {"error": str(exc)})
        except OSError:
            self.close_connection = True
            self._send(500, {"error": "System operation failed; check device permissions and configuration path"})

    def _events(self):
        client = self.server.runtime.bus.subscribe()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        self.connection.settimeout(5)
        try:
            self.wfile.write(b"retry: 2000\n\n")
            self.wfile.flush()
            while not self.server.runtime.stop_event.is_set():
                try:
                    event = client.get(timeout=1)
                    body = "id: %d\ndata: %s\n\n" % (event["id"], json.dumps(event, ensure_ascii=False))
                except queue.Empty:
                    body = ": heartbeat\n\n"
                self.wfile.write(body.encode("utf-8"))
                self.wfile.flush()
        except (OSError, socket.timeout):
            pass
        finally:
            self.server.runtime.bus.unsubscribe(client)
