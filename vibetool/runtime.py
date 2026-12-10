import copy
import os
import shutil
import subprocess
import threading
import time

from .actions import ActionRunner
from .config import CONTROLS, ConfigStore
from .device import Device, discover
from .events import EventBus
from .gestures import Gestures
from .settings import SettingsStore
from .text_helper import TextClient
from .protocol import lighting_commands
from .uinput import FakeInput, UInput
from .voice import Voice
from .dictaphone import Dictaphone
from .callrec import CallRecorder
from . import audio_devices
from . import voice_backends
from . import voice_install
from . import follow
from . import i18n
from .i18n import t


class Runtime:
    def __init__(self, config=None, simulate=False):
        self.lock = threading.RLock()
        self.store = ConfigStore(config)
        self.settings = SettingsStore()
        try:
            i18n.set_language(self.settings.value["language"])
        except ValueError:
            pass
        self.bus = EventBus()
        self.simulate = simulate
        self.backend = FakeInput(self.bus) if simulate else UInput()
        self.helper = TextClient()
        self.voice = Voice(lambda: self.store.value["voice"], self.bus, self.deliver_voice)
        self.dictaphone = Dictaphone(lambda: self.store.value["dictaphone"],
                                     lambda: self.store.value, self.bus)
        self.callrec = CallRecorder(lambda: self.store.value["callrec"],
                                    lambda: self.store.value, self.bus)
        self.installer = voice_install.Installer()
        self.runner = ActionRunner(self.backend, self.bus, self.deliver_text,
                                   self.switch, self.voice_action, simulate)
        self.gestures = Gestures(self.dispatch, **{"pulse_ms": 80,
                                                     **self.store.value["gestures"]})
        self.device = Device(self.raw_event, self.control_event, self.device_status)
        self.overlays = {}
        self.preview_until = 0
        self.last_raw = None
        self.status = {"connected": simulate, "error": None, "battery": None, "online": None, "lighting": None, "light_operation": None}
        self.candidates = []
        self.stop_event = threading.Event()
        self.refresh_requested = threading.Event()
        self.follow_selection = None
        self.follow_identity = None
        self.focus = {}
        self.focus_ttl = 20.0
        self.follow_status = {"enabled": False, "available": False, "error": "", "window": None, "rule": None}
        self.follow_thread = threading.Thread(target=self._follow_loop, name="application-follow", daemon=True)
        self.thread = threading.Thread(target=self._loop, name="device-runtime", daemon=True)

    def start(self):
        self.thread.start()
        self.follow_thread.start()

    def selection(self):
        return self.follow_selection or (self.store.value["active_profile"], self.store.value["active_layer"])

    def recover_calls(self):
        """Finalise recordings interrupted by a previous crash, once at daemon start."""
        try:
            self.callrec.recover()
        except OSError:
            pass

    def install_voice(self, model_id):
        def publish(event):
            if "installed" in event:
                installed = dict(event["installed"])
                installed.pop("model", None)
                self.configure_voice(installed)
            self.bus.publish("voice_install", **event)

        self.installer.start(model_id, publish)

    def configure_voice(self, values):
        with self.lock:
            config = copy.deepcopy(self.store.value)
            for key, value in values.items():
                if key in config["voice"]:
                    config["voice"][key] = value
            self.save(config)

    def set_focus(self, app, focused):
        """Desktop clients report their own focus; no X11 or compositor access is needed."""
        with self.lock:
            self.focus[app] = (bool(focused), time.monotonic())
            self.bus.publish("focus", app=app, focused=bool(focused))

    def focus_state(self, app):
        """True/False, or None when the client has never reported (legacy plugin)."""
        with self.lock:
            report = self.focus.get(app)
            if report is None:
                return None
            focused, moment = report
            if focused and time.monotonic() - moment > self.focus_ttl:
                return False  # The client closed while focused and stopped the heartbeat.
            return focused

    def voice_claim(self, app=None):
        """Only the focused client may claim, so a background terminal cannot steal the text."""
        with self.lock:
            if app:
                if self.focus_state(app) is False:
                    return ""
                focused = {name for name in self.focus if self.focus_state(name)}
                if focused and app not in focused:
                    return ""
        return self.voice.claim()

    def bindings(self, control):
        config = self.store.value
        profile, base_layer = self.selection()
        layer = list(self.overlays.values())[-1] if self.overlays else base_layer
        layers = config["profiles"][profile]["layers"]
        result = {}
        for trigger, action in layers[layer]["bindings"].get(control, {}).items():
            index = layer
            while action.get("type") == "inherit" and index > 0:
                index -= 1
                action = layers[index]["bindings"].get(control, {}).get(trigger, {"type": "none"})
            if action.get("type") == "inherit":
                action = {"type": "none"}
            result[trigger] = action
        single = result.get("single", {})
        if single.get("type") in ("voice", "momentary_layer") or single.get("mode") == "hold":
            return {"single": single}
        return result

    def raw_event(self, signature, pressed, pulse):
        with self.lock:
            if pressed:
                self.last_raw = signature
            self.bus.publish("raw", signature=signature, pressed=pressed, pulse=pulse)
            control = self.store.value["device"]["mapping"].get(signature)
            if control:
                if control in ("cw", "ccw"):
                    if pressed:
                        self.control_event(control, True, True)
                else:
                    self.control_event(control, pressed, pulse)

    def control_event(self, control, pressed, pulse=False):
        if control not in CONTROLS:
            raise ValueError("Unknown control")
        with self.lock:
            self.bus.publish("control", control=control, pressed=pressed, pulse=pulse)
            if self.store.error or self.preview_until > time.monotonic():
                return
            if not self.simulate and not self.device.selected:
                return
            self.gestures.edge(control, pressed, self.bindings(control), pulse)

    def dispatch(self, control, action, edge):
        kind = action["type"]
        self.bus.publish("gesture", control=control, gesture=edge, action=kind)
        if kind == "momentary_layer":
            if edge == "press":
                self.overlays[control] = action["index"]
            else:
                self.overlays.pop(control, None)
            self.bus.publish("state_changed")
        elif kind == "voice" and action.get("operation") == "ptt":
            if self.dictaphone.state == "recording":
                self.bus.publish("notice", message=t("msg.dictaphone.busy"))
                return
            if not self.simulate:
                self.voice.start() if edge == "press" else self.voice.stop()
            else:
                self.bus.publish("simulated_action", action="voice_" + edge)
        elif kind == "dictaphone":
            self.dictaphone_action(action.get("operation", "toggle"))
        elif kind == "callrec":
            self.callrec_action(action.get("operation", "toggle"))
        elif kind in ("layer", "profile"):
            # Layer changes must take effect before the next physical edge.
            self.switch(action)
        elif kind == "voice":
            self.voice_action(action["operation"])
        elif kind == "shortcut" and action.get("mode") == "hold":
            self.backend.hold_shortcut(action["keys"], edge == "press", control)
        else:
            self.runner.submit(copy.deepcopy(action))

    def dictaphone_action(self, operation):
        if operation == "stop":
            self.dictaphone.stop()
            return
        if operation == "toggle" and self.dictaphone.state == "recording":
            self.dictaphone.stop()
            return
        if self.voice.state != "idle":
            self.bus.publish("notice", message=t("msg.dictaphone.voice_busy"))
            return
        self.dictaphone.start()

    def callrec_action(self, operation):
        if operation == "stop":
            self.callrec.stop()
            return None
        if operation == "toggle" and self.callrec.state == "recording":
            self.callrec.stop()
            return None
        try:
            self.callrec.start()
        except ValueError as exc:
            self.bus.publish("notice", message=str(exc))
            return str(exc)
        return None

    def voice_action(self, operation):
        if operation == "cancel":
            self.runner.cancel()
            self.voice.cancel()
        elif operation == "confirm":
            self.voice.confirm()
        elif operation == "erase":
            self.erase_voice_text()

    def erase_voice_text(self):
        """Delete the last delivered transcript from the focused field."""
        text = self.voice.last_text
        if not text:
            self.bus.publish("notice", message=t("msg.voice.nothing_to_erase"))
            return
        # The OpenCode pill appends one space after the claimed transcript.
        count = len(text) + (1 if self.voice.last_claimed else 0)
        self.voice.last_text, self.voice.last_claimed = "", False
        for _ in range(min(count, 1000)):
            self.backend.shortcut("BACKSPACE")

    def switch(self, action):
        with self.lock:
            self.gestures.reset()
            self.overlays.clear()
            profile, layer = self.selection()
            if action["type"] == "profile":
                if action["id"] not in self.store.value["profiles"]:
                    raise ValueError("Unknown profile")
                profile, layer = action["id"], 0
            else:
                layer = action["index"]
            if self.follow_selection is not None:
                self.follow_selection = (profile, layer)
            else:
                self.store.value.update(active_profile=profile, active_layer=layer)
            if self.dictaphone.state == "recording":
                self.bus.publish("notice", message=t("msg.dictaphone.still_recording"))
            self.bus.publish("state_changed")

    def deliver_text(self, text, insert=True, cancelled=None):
        if self.simulate:
            self.bus.publish("simulated_action", action="text")
            return
        x11 = os.environ.get("XDG_SESSION_TYPE") == "x11"
        self.helper.send(text, show=not (x11 and insert))
        if x11 and insert:
            if cancelled:
                if cancelled.wait(0.1):
                    return
            else:
                time.sleep(0.1)
            self.backend.shortcut("CTRL+V", cancelled)
        else:
            self.bus.publish("notice", message=t("msg.text.copied"))

    def deliver_voice(self, text):
        self.deliver_text(text, insert=True)

    def device_status(self, event):
        with self.lock:
            if event["kind"] == "battery":
                self.status["battery"] = dict(event, updated_at=time.time())
            elif event["kind"] == "lighting":
                self.status["lighting"] = dict(event, updated_at=time.time())
                operation = self.status["light_operation"]
                if operation and operation["state"] == "pending":
                    if (event["mode"], event["brightness"]) == (operation["mode"], operation["brightness"]):
                        operation.update(state="confirmed", message=t("msg.lighting.confirmed"))
            elif event["kind"] == "online":
                self.status["online"] = event["online"]
                if not event["online"]:
                    self.cancel()
                    self.status.update(battery=None, lighting=None)
            self.bus.publish("device", **event)

    def read_device_status(self):
        with self.lock:
            if self.simulate:
                raise ValueError(t("err.device.absent"))
            self.device.request_status()

    def set_lighting(self, mode, brightness):
        commands = lighting_commands(mode, brightness)
        with self.lock:
            if self.simulate or not self.device.selected or self.status["online"] is not True:
                raise ValueError(t("err.lighting.offline"))
            if not self.status["lighting"]:
                raise ValueError(t("err.lighting.unread"))
            operation = self.status["light_operation"]
            if operation and operation["state"] == "pending":
                raise ValueError(t("err.lighting.pending"))
            self.device.queue_commands(commands)
            self.status["light_operation"] = {
                "state": "pending", "mode": mode, "brightness": brightness,
                "deadline": time.monotonic() + 5,
                "message": t("msg.lighting.pending")}
            self.bus.publish("state_changed")

    def cancel(self):
        self.gestures.reset()
        self.overlays.clear()
        self.runner.cancel()
        self.voice.cancel()

    def preview(self, seconds):
        if type(seconds) not in (int, float) or not 0 <= seconds <= 30:
            raise ValueError("Preview lease must be 0..30 seconds")
        with self.lock:
            self.cancel()
            self.preview_until = time.monotonic() + seconds if seconds else 0
            self.bus.publish("state_changed")

    def save(self, value):
        with self.lock:
            # Validate and persist before changing the running configuration.
            self.store.save(value)
            self.follow_selection = self.follow_identity = None
            self.cancel()
            self.gestures = Gestures(self.dispatch, **{"pulse_ms": 80,
                                                     **self.store.value["gestures"]})
            self.refresh_requested.set()
            self.bus.publish("state_changed")

    def state(self):
        with self.lock:
            return {
                "simulate": self.simulate, "device": copy.deepcopy(self.status),
                "devices": copy.deepcopy(self.candidates),
                "selected": copy.deepcopy(self.device.selected),
                "config_error": self.store.error,
                "active_profile": self.selection()[0],
                "auto_follow": copy.deepcopy(self.follow_status),
                "active_layer": list(self.overlays.values())[-1] if self.overlays else self.selection()[1],
                "preview": self.preview_until > time.monotonic(),
                "last_raw": self.last_raw, "voice": self.voice.snapshot(),
                "dictaphone": self.dictaphone.snapshot(),
                "callrec": self.callrec.snapshot(),
                "language": i18n.current(), "languages": i18n.available(),
                "theme": self.settings.value.get("theme", "dark"),
                "accent": self.settings.value.get("accent", "amber"),
                "focus": {app: report[0] for app, report in self.focus.items()},
            }

    def select_profile(self, profile_id, layer=0):
        """Activate a profile and persist it, so the deck and the UI agree after a restart."""
        with self.lock:
            if profile_id not in self.store.value["profiles"]:
                raise ValueError("Unknown profile")
            self.gestures.reset()
            self.overlays.clear()
            self.follow_selection = None
            self.store.value["active_profile"] = profile_id
            self.store.value["active_layer"] = int(layer)
            try:
                self.store.save(self.store.value)
            except (OSError, ValueError):
                # A read-only home must not block a launch; the switch still applies here.
                pass
            self.bus.publish("state_changed")
            return profile_id

    def set_accent(self, accent):
        with self.lock:
            self.settings.set_accent(accent)
            self.bus.publish("state_changed")
            return accent

    def set_theme(self, theme):
        with self.lock:
            selected = self.settings.set_theme(theme)
            self.bus.publish("state_changed")
            return selected

    def set_language(self, language):
        """Persist and apply an interface/daemon language change."""
        with self.lock:
            self.settings.set_language(language)
            i18n.set_language(language)
            self.bus.publish("state_changed")
            return i18n.current()

    def capabilities(self):
        return {
            "auto_follow": {"available": follow.availability()[0], "reason": follow.availability()[1]},
            "session": os.environ.get("XDG_SESSION_TYPE", "unknown"),
            "uinput_access": os.access("/dev/uinput", os.W_OK),
            "recorder": ("parec" if shutil.which("parec")
                         else "pw-record" if shutil.which("pw-record") else None),
            "parec": bool(shutil.which("parec")),
            "callrec": {"available": audio_devices.available(),
                        "recorder": "parec" if shutil.which("parec") else None},
            "vinput": {
                "fcitx5_on_path": bool(shutil.which("fcitx5")),
                "cli_on_path": bool(shutil.which("vinput")),
                "trigger": "RIGHTALT (held shortcut)",
                "note": "PATH checks do not detect Flatpak or prove the addon is running",
            },
            "whisper": bool(shutil.which(self.store.value["voice"]["whisper_executable"])),
            "voice_backends": voice_backends.describe(),
            "voice_models": voice_install.installed_models(),
            "voice_install": self.installer.snapshot(),
            "voice_network": voice_backends.select(
                self.store.value["voice"]).uses_network(self.store.value["voice"]),
            "automatic_paste": os.environ.get("XDG_SESSION_TYPE") == "x11",
            "application_focus": os.environ.get("XDG_SESSION_TYPE") == "x11" and bool(shutil.which("wmctrl")),
            "wayland_text": "clipboard-and-manual-paste",
            "hardware_writes": {
                "brightness": "vendor-readback", "lights": "vendor-readback",
                "key_tables": "unverified-disabled", "studio_heartbeat": "disabled",
            },
            "battery": "active-query-every-20-seconds",
            "languages": {"available": i18n.available(), "current": i18n.current()},
            "stack": {"core": "Python 3.8+", "ui": "JavaScript / HTML / CSS",
                      "text_helper": "Python / GTK3", "offline_asr": "Vosk / sherpa-onnx / whisper.cpp (external)"},
        }

    def update_follow(self, window, settings, available=True, error=""):
        """Apply one observation under the runtime lock, without persisting switches."""
        with self.lock:
            previous_status = self.follow_status
            rule = follow.match_rule(window or {}, settings["rules"]) if available else None
            self.follow_status = {"enabled": settings["enabled"], "available": available,
                                  "error": error, "window": window, "rule": rule["id"] if rule else None}
            target = ((rule["profile"], rule["layer"]) if rule else
                      (settings["default_profile"], settings["default_layer"]))
            identity = ((window or {}).get("id"), rule["id"] if rule else None, target, available)
            if not settings["enabled"]:
                identity = None
                target = None
            if identity != self.follow_identity or (target is None and self.follow_selection is not None):
                if (target or (self.store.value["active_profile"], self.store.value["active_layer"])) != self.selection():
                    # Release held shortcuts before changing which profile consumes edges.
                    self.cancel()
                self.follow_selection = target
                self.follow_identity = identity
                self.bus.publish("state_changed")
            elif previous_status != self.follow_status:
                self.bus.publish("state_changed")

    def _follow_loop(self):
        while not self.stop_event.wait(0.4):
            with self.lock:
                settings = copy.deepcopy(self.store.value["auto_follow"])
                valid = not self.store.error
            available, error = follow.availability()
            window = None
            if settings["enabled"] and available and valid:
                try:
                    window = follow.active_window()
                except (OSError, subprocess.TimeoutExpired):
                    available, error = False, t("msg.follow.window_unreadable")
            with self.lock:
                if self.store.value["auto_follow"] == settings and valid:
                    self.update_follow(window, settings, available, error)

    def _loop(self):
        next_scan = 0
        while not self.stop_event.wait(0.01):
            with self.lock:
                now = time.monotonic()
                try:
                    if self.refresh_requested.is_set():
                        self.refresh_requested.clear()
                        self.cancel()
                        self.device.close()
                        next_scan = 0
                    if not self.simulate:
                        if now >= next_scan:
                            next_scan = now + 3
                            self.candidates = discover()
                            if not self.device.selected and not self.store.error:
                                self.device.connect(self.candidates, self.store.value["device"])
                                self.status.update(connected=True, error=None, battery=None, online=None, lighting=None, light_operation=None)
                                self.bus.publish("state_changed")
                        self.device.poll()
                    operation = self.status["light_operation"]
                    if operation and operation["state"] == "pending" and now >= operation["deadline"]:
                        operation.update(state="timeout", message=t("msg.lighting.timeout"))
                        self.bus.publish("state_changed")
                    self.gestures.tick()
                    if self.preview_until and now >= self.preview_until:
                        self.preview_until = 0
                        self.bus.publish("state_changed")
                except OSError as exc:
                    changed = self.status["connected"] or self.status["error"] != str(exc)
                    self.cancel()
                    self.device.close()
                    self.status.update(connected=False, error=str(exc), battery=None, online=None, lighting=None, light_operation=None)
                    if changed:
                        self.bus.publish("state_changed")
            self.voice.tick()
            self.dictaphone.tick()
            self.callrec.tick()

    def close(self):
        self.stop_event.set()
        if self.thread.is_alive():
            self.thread.join(timeout=4)
        if self.follow_thread.is_alive():
            self.follow_thread.join(timeout=2)
        with self.lock:
            self.cancel()
            self.device.close()
        self.voice.close()
        self.callrec.close()
        self.runner.close()
        self.helper.close()
