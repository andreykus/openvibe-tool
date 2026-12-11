import http.client
import io
import json
import os
import queue
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from vibetool.config import default_config
from vibetool.runtime import Runtime
from vibetool.server import Server


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"XDG_DATA_HOME": self.temp.name})
        self.env.start()
        self.runtime = Runtime(Path(self.temp.name) / "config.json", simulate=True)
        self.client = self.runtime.bus.subscribe()

    def tearDown(self):
        self.runtime.close()
        self.env.stop()
        self.temp.cleanup()

    def _callrec_audio(self):
        from contextlib import ExitStack

        class FakeProcess:
            pid = 0

            def __init__(self):
                self.stdout = io.BytesIO(b"\0\0" * 1600)

            def poll(self):
                return 0

        stack = ExitStack()
        stack.enter_context(mock.patch("vibetool.audio_devices.available", return_value=True))
        stack.enter_context(mock.patch("vibetool.audio_devices.resolve", return_value={
            "mic": {"name": "mic", "description": "Mic", "default": True},
            "system": {"name": "sink.monitor", "description": "Monitor",
                       "default": True, "sink": "sink", "monitor": "sink.monitor"}}))
        stack.enter_context(mock.patch("vibetool.callrec.subprocess.Popen",
                                      side_effect=lambda *args, **kwargs: FakeProcess()))
        stack.enter_context(mock.patch("vibetool.callrec.terminate"))
        stack.enter_context(mock.patch("vibetool.callrec.cue"))
        return stack

    def test_callrec_and_push_to_talk_run_together(self):
        with self._callrec_audio():
            self.runtime.callrec_action("start")
            self.assertEqual(self.runtime.callrec.state, "recording")
            with mock.patch.object(self.runtime.voice, "start") as started, \
                    mock.patch.object(self.runtime.voice, "stop") as stopped:
                self.runtime.simulate = False
                self.runtime.dispatch("top", {"type": "voice", "operation": "ptt"}, "press")
                self.runtime.dispatch("top", {"type": "voice", "operation": "ptt"}, "release")
            started.assert_called_once()
            stopped.assert_called_once()
            self.assertEqual(self.runtime.callrec.state, "recording")
            self.runtime.callrec.stop()

    def test_callrec_and_dictaphone_run_together(self):
        with self._callrec_audio():
            self.runtime.callrec_action("start")
            with mock.patch.object(self.runtime.dictaphone, "start") as started:
                self.runtime.dictaphone_action("toggle")
                started.assert_called_once()
            self.assertEqual(self.runtime.callrec.state, "recording")
            self.runtime.callrec.stop()

    def test_second_callrec_is_reported_without_resetting_the_session(self):
        with self._callrec_audio():
            self.runtime.callrec_action("start")
            while not self.client.empty():
                self.client.get_nowait()
            error = self.runtime.callrec_action("start")
            self.assertTrue(error)
            self.assertEqual(self.runtime.callrec.state, "recording")
            notices = []
            while not self.client.empty():
                event = self.client.get_nowait()
                if event.get("type") == "notice":
                    notices.append(event.get("message"))
            self.assertTrue(any(error in message for message in notices))
            self.runtime.callrec.stop()

    def test_erase_removes_the_last_claimed_transcript(self):
        self.runtime.voice.last_text = "привет"
        self.runtime.voice.last_claimed = True
        self.runtime.erase_voice_text()
        events = []
        while not self.client.empty():
            events.append(self.client.get_nowait())
        presses = [event for event in events
                   if event.get("type") == "simulated_action"
                   and event.get("action") == "shortcut"
                   and event.get("keys") == "BACKSPACE"]
        self.assertEqual(len(presses), 7)  # six letters plus the pill's trailing space
        self.assertEqual(self.runtime.voice.last_text, "")

    def test_erase_without_a_transcript_reports_a_notice(self):
        self.runtime.erase_voice_text()
        events = []
        while not self.client.empty():
            events.append(self.client.get_nowait())
        self.assertTrue(any(event.get("type") == "notice" for event in events))

    def test_preview_suppresses_execution(self):
        self.runtime.preview(15)
        self.runtime.control_event("knob", True)
        self.assertFalse(self.runtime.gestures.down)
        self.runtime.preview(0)
        self.runtime.control_event("knob", True)
        deadline = time.monotonic() + 1
        events = []
        while time.monotonic() < deadline:
            try:
                event = self.client.get(timeout=.1)
                events.append(event["type"])
                if "simulated_action" in events:
                    break
            except queue.Empty:
                pass
        self.assertIn("simulated_action", events)

    def test_voice_is_global_and_focus_is_informational(self):
        self.runtime.set_focus("opencode-desktop", False)
        self.assertEqual(self.runtime.focus_state("opencode-desktop"), False)
        with mock.patch.object(self.runtime.voice, "start") as started, \
                mock.patch.object(self.runtime.voice, "stop") as stopped:
            self.runtime.simulate = False
            self.runtime.dispatch("top", {"type": "voice", "operation": "ptt"}, "press")
            self.runtime.dispatch("top", {"type": "voice", "operation": "ptt"}, "release")
        started.assert_called_once()
        stopped.assert_called_once()

    def test_momentary_layer_releases_original_binding(self):
        config = default_config()
        config["profiles"]["default"]["layers"][0]["bindings"]["top"] = {
            "single": {"type": "momentary_layer", "index": 2}}
        self.runtime.save(config)
        self.runtime.control_event("top", True)
        self.assertEqual(self.runtime.state()["active_layer"], 2)
        self.runtime.control_event("top", False)
        self.assertEqual(self.runtime.state()["active_layer"], 0)

    def test_cancel_clears_keys_pending_gestures_and_voice(self):
        self.runtime.backend.held.add(29)
        self.runtime.control_event("top", True)
        self.runtime.cancel()
        self.assertFalse(self.runtime.backend.held)
        self.assertFalse(self.runtime.gestures.down)
        self.assertEqual(self.runtime.voice.state, "idle")

    def test_failed_save_preserves_running_config(self):
        config = default_config()
        config["version"] = 100
        with self.assertRaises(ValueError):
            self.runtime.save(config)
        self.assertEqual(self.runtime.store.value["version"], 1)

    def test_simulation_never_executes_shell_or_text_helper(self):
        with mock.patch("vibetool.actions.subprocess.Popen") as popen, \
                mock.patch.object(self.runtime.helper, "send") as helper:
            self.runtime.runner.submit({"type": "shell", "value": "exit 1"})
            self.runtime.runner.submit({"type": "text", "value": "hello"})
            time.sleep(.1)
            popen.assert_not_called()
            helper.assert_not_called()

    def test_macro_cancellation(self):
        self.runtime.runner.submit({"type": "macro", "steps": [
            {"delay_ms": 1000}, {"type": "shell", "value": "never"}]})
        time.sleep(.03)
        self.runtime.runner.cancel()
        time.sleep(.05)
        events = []
        while not self.client.empty():
            events.append(self.client.get_nowait())
        self.assertFalse(any(event["type"] == "simulated_action" for event in events))

    def test_slow_subscriber_is_bounded(self):
        for i in range(300):
            self.runtime.bus.publish("test", value=i)
        self.assertEqual(self.client.qsize(), 128)


class APITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.previous_home = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = self.temp.name
        self.runtime = Runtime(Path(self.temp.name) / "config.json", simulate=True)
        self.server = Server(self.runtime, 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_port

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.runtime.close()
        self.temp.cleanup()
        if self.previous_home is None:
            os.environ.pop("XDG_CONFIG_HOME", None)
        else:
            os.environ["XDG_CONFIG_HOME"] = self.previous_home

    def request(self, path, body=None, method="GET", headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        supplied = {"Host": "127.0.0.1:%d" % self.port}
        if body is not None:
            supplied["Content-Type"] = "application/json"
        supplied.update(headers or {})
        connection.request(method, path, json.dumps(body) if body is not None else None, supplied)
        response = connection.getresponse()
        status = response.status
        data = response.read()
        connection.close()
        return status, data

    def test_state_and_ui(self):
        status, raw = self.request("/api/state")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["token"], self.server.token)
        self.assertTrue(json.loads(raw)["simulate"])
        self.assertIn("VibeTool".encode("utf-8"), self.request("/")[1])

    def test_focus_report_gates_voice_without_a_token(self):
        status, raw = self.request("/api/focus", {"app": "opencode-desktop", "focused": False}, "POST")
        self.assertEqual(status, 200, raw)
        self.assertEqual(self.runtime.focus_state("opencode-desktop"), False)
        self.assertEqual(self.request("/api/focus", {"app": "opencode-desktop", "focused": "no"}, "POST")[0], 400)
        self.assertEqual(self.request("/api/focus", {"app": "", "focused": True}, "POST")[0], 400)
        self.assertEqual(self.request("/api/focus", None, "OPTIONS")[0], 204)

    def test_voice_model_catalogue_and_install_endpoint(self):
        status, raw = self.request("/api/voice/models")
        self.assertEqual(status, 200)
        models = json.loads(raw)["models"]
        self.assertEqual({model["engine"] for model in models}, {"vosk", "sherpa", "gigaam"})
        headers = {"X-VibeTool-Token": self.server.token}
        with mock.patch.object(self.runtime, "install_voice") as install:
            self.assertEqual(self.request("/api/voice/install", {"model": "vosk-small-ru"},
                                          "POST", headers)[0], 200)
            install.assert_called_once_with("vosk-small-ru")
        self.assertEqual(self.request("/api/voice/install", {"model": 1}, "POST", headers)[0], 400)
        self.assertEqual(self.request("/api/voice/install", {"model": "unknown"},
                                      "POST", headers)[0], 400)

    def test_presets_and_hardware_api_boundaries(self):
        status, raw = self.request("/api/presets")
        self.assertEqual(status, 200)
        presets = json.loads(raw)
        self.assertEqual(len(presets), 10)
        self.assertEqual(presets["dictaphone"]["profile"]["layers"][0]["bindings"]["top"]["single"]["type"], "dictaphone")
        self.assertEqual(self.request("/api/device/lighting", {"mode": 1, "brightness": 7}, "POST")[0], 403)
        headers = {"X-VibeTool-Token": self.server.token}
        self.assertEqual(self.request("/api/device/lighting", {"mode": 1, "brightness": 7}, "POST", headers)[0], 400)
        self.assertEqual(self.request("/api/device/lighting", {"mode": True, "brightness": 7}, "POST", headers)[0], 400)
        self.assertEqual(self.request("/api/device/status", {}, "POST", headers)[0], 400)
        self.assertFalse(self.runtime.device.commands)
        with mock.patch("vibetool.cli_terminal.launch") as launch:
            self.assertEqual(self.request("/api/cli/launch", {"tool": "codex"}, "POST", headers)[0], 400)
            launch.assert_not_called()

    def test_dictaphone_state_and_recordings_are_exposed(self):
        status, raw = self.request("/api/dictaphone")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["state"], "idle")
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch("vibetool.dictaphone.recordings_dir", return_value=Path(directory)):
                status, raw = self.request("/api/recordings")
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(raw)["recordings"], [])
        headers = {"X-VibeTool-Token": self.server.token}
        self.assertEqual(self.request("/api/dictaphone", {"operation": "bad"}, "POST", headers)[0], 400)

    def test_callrec_state_and_validation(self):
        status, raw = self.request("/api/calls/state")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["state"], "idle")
        headers = {"X-VibeTool-Token": self.server.token}
        self.assertEqual(self.request("/api/calls", {"operation": "bad"}, "POST", headers)[0], 400)
        with mock.patch.object(self.runtime, "callrec_action") as action:
            action.return_value = None
            status, raw = self.request("/api/calls", {"operation": "start"}, "POST", headers)
            self.assertEqual(status, 200)
            action.assert_called_once_with("start")
            self.assertEqual(json.loads(raw)["call"]["state"], "idle")

    def test_callrec_busy_is_reported_as_400(self):
        headers = {"X-VibeTool-Token": self.server.token}
        with mock.patch.object(self.runtime, "callrec_action", return_value="busy") as action:
            status, raw = self.request("/api/calls", {"operation": "start"}, "POST", headers)
        self.assertEqual(status, 400)
        self.assertIn("busy", json.loads(raw)["error"])
        action.assert_called_once_with("start")

    def test_callrec_devices_and_probe(self):
        devices = {"sources": [{"name": "mic", "description": "Mic", "kind": "source",
                                "is_monitor": False, "is_default": True, "available": True}],
                   "sinks": [{"name": "sink", "description": "Output", "kind": "sink",
                              "is_monitor": False, "is_default": True, "available": True}]}
        with mock.patch("vibetool.audio_devices.devices", return_value=dict(devices)):
            status, raw = self.request("/api/calls/devices")
        self.assertEqual(status, 200)
        body = json.loads(raw)
        self.assertEqual(body["sources"][0]["name"], "mic")
        self.assertEqual(body["selected"], {"source": "", "sink": ""})
        probe = {"duration_ms": 1500,
                 "mic": {"level_dbfs": -20.0, "ok": True, "reason": ""},
                 "system": {"level_dbfs": None, "ok": False, "reason": "silent"},
                 "suggestions": []}
        headers = {"X-VibeTool-Token": self.server.token}
        with mock.patch("vibetool.audio_devices.probe", return_value=probe) as called:
            status, raw = self.request("/api/calls/probe", {"source": "mic", "sink": "sink"},
                                       "POST", headers)
        self.assertEqual(status, 200)
        called.assert_called_once_with("mic", "sink")
        self.assertEqual(json.loads(raw)["probe"]["mic"]["ok"], True)
        self.assertEqual(self.request("/api/calls/probe", {"source": 1}, "POST", headers)[0], 400)

    def test_callrec_recordings_api(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            call_id = "20261209-181500-a1b2c3"
            import wave
            with wave.open(str(root / (call_id + ".wav")), "wb") as output:
                output.setnchannels(1)
                output.setsampwidth(2)
                output.setframerate(16000)
                output.writeframes(b"\0\0" * 1600)
            (root / (call_id + ".json")).write_text(json.dumps({
                "id": call_id, "name": "Созвон", "created_at": 1, "duration_ms": 100,
                "size_bytes": 3200, "status": "ready", "transcript": "привет",
                "backend": "", "error": ""}), encoding="utf-8")
            headers = {"X-VibeTool-Token": self.server.token}
            with mock.patch("vibetool.callrec.calls_dir", return_value=root):
                status, raw = self.request("/api/calls")
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(raw)["calls"][0]["name"], "Созвон")
                status, raw = self.request("/api/calls/" + call_id + "/audio",
                                           headers={"Range": "bytes=0-99"})
                self.assertEqual(status, 206)
                self.assertEqual(len(raw), 100)
                status, raw = self.request("/api/calls/" + call_id + "/text")
                self.assertEqual(status, 200)
                self.assertEqual(raw.decode("utf-8"), "привет")
                status, raw = self.request("/api/calls/" + call_id, {"name": "Новое"},
                                           "PATCH", headers)
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(raw)["call"]["name"], "Новое")
                with mock.patch.object(self.runtime.callrec, "retry",
                                       return_value={"id": call_id, "status": "transcribing"}):
                    status, raw = self.request("/api/calls/" + call_id + "/transcribe", {},
                                               "POST", headers)
                    self.assertEqual(status, 200)
                    self.assertEqual(json.loads(raw)["call"]["status"], "transcribing")
                self.assertEqual(self.request("/api/calls/" + call_id, {}, "DELETE", headers)[0], 200)
                self.assertEqual(self.request("/api/calls")[0], 200)
                self.assertEqual(json.loads(self.request("/api/calls")[1])["calls"], [])

    def test_window_listing_and_cli_launcher_are_bounded(self):
        with mock.patch("vibetool.follow.windows", return_value=[{"id": "0x1", "title": "App", "wm_class": "app.App", "role": ""}]):
            status, data = self.request("/api/windows")
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(data)["windows"][0]["id"], "0x1")
        with mock.patch("vibetool.follow.windows", side_effect=OSError("gone")):
            self.assertEqual(self.request("/api/windows")[0], 400)
        headers = {"X-VibeTool-Token": self.server.token}
        self.runtime.simulate = False
        with mock.patch("vibetool.cli_terminal.launch") as launch:
            self.assertEqual(self.request("/api/cli/launch", {"tool": "codex"}, "POST", headers)[0], 200)
            launch.assert_called_once_with("codex")
        with mock.patch("vibetool.cli_terminal.launch", side_effect=ValueError("bad tool")):
            self.assertEqual(self.request("/api/cli/launch", {"tool": "other"}, "POST", headers)[0], 400)

    def test_host_origin_token(self):
        self.assertEqual(self.request("/api/state", headers={"Host":"evil.example"})[0], 403)
        self.assertEqual(self.request("/api/state", headers={"Origin":"https://evil.example"})[0], 403)
        self.assertEqual(self.request("/api/cancel", {}, "POST")[0], 403)
        self.assertEqual(self.request("/api/cancel", {}, "POST",
                                     {"X-VibeTool-Token":self.server.token})[0], 200)

    def test_save_export_import(self):
        config = default_config()
        config["active_layer"] = 2
        headers = {"X-VibeTool-Token":self.server.token}
        self.assertEqual(self.request("/api/config", config, "PUT", headers)[0], 200)
        self.assertEqual(json.loads(self.request("/api/config")[1])["active_layer"], 2)
        config["active_layer"] = 99
        self.assertEqual(self.request("/api/config", config, "PUT", headers)[0], 400)

    def test_profile_switch_endpoint(self):
        token = json.loads(self.request("/api/state")[1])["token"]
        status, raw = self.request("/api/profile", {"id": "default"}, "POST",
                                   {"X-VibeTool-Token": token})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["profile"], "default")
        state = json.loads(self.request("/api/state")[1])
        self.assertEqual(state["active_profile"], "default")
        config = json.loads(self.request("/api/config")[1])
        self.assertIn("default", config["profiles"])
        self.assertEqual(config["active_profile"], "default")
        status, _ = self.request("/api/profile", {"id": "nope"}, "POST",
                                 {"X-VibeTool-Token": token})
        self.assertEqual(status, 400)

    def test_preview_and_simulation(self):
        headers = {"X-VibeTool-Token":self.server.token}
        self.assertEqual(self.request("/api/preview", {"seconds":15}, "POST", headers)[0], 200)
        self.assertEqual(self.request("/api/simulate", {"control":"top","pressed":True}, "POST", headers)[0], 200)
        self.assertTrue(self.runtime.state()["preview"])
        self.assertFalse(self.runtime.gestures.down)
        self.assertEqual(self.request("/api/simulate", {"control":"top","pressed":"yes"}, "POST", headers)[0], 400)

    def test_sse_delivers_event(self):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        connection.request("GET", "/api/events")
        response = connection.getresponse()
        self.assertEqual(response.status, 200)
        self.assertEqual(response.fp.readline(), b"retry: 2000\n")
        response.fp.readline()
        self.runtime.bus.publish("test", value=42)
        self.assertTrue(response.fp.readline().startswith(b"id: "))
        self.assertIn(b'"value": 42', response.fp.readline())
        connection.close()

    def test_path_traversal(self):
        self.assertEqual(self.request("/../vibetool/config.py")[0], 404)


if __name__ == "__main__":
    unittest.main()


class DeliveryTests(unittest.TestCase):
    def runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Runtime(Path(directory) / "config.json", simulate=True)
        runtime.simulate = False
        return runtime

    def test_x11_delivery_copies_then_pastes(self):
        runtime = self.runtime()
        runtime.helper = mock.Mock()
        runtime.backend = mock.Mock()
        with mock.patch.dict(os.environ, {"XDG_SESSION_TYPE": "x11"}):
            runtime.deliver_text("привет")
        runtime.helper.send.assert_called_once_with("привет", show=False)
        runtime.backend.shortcut.assert_called_once()
        self.assertEqual(runtime.backend.shortcut.call_args[0][0], "CTRL+V")
        runtime.close()

    def test_wayland_delivery_copies_and_notifies(self):
        runtime = self.runtime()
        runtime.helper = mock.Mock()
        runtime.backend = mock.Mock()
        runtime.bus.subscribe()
        with mock.patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland"}):
            runtime.deliver_text("привет")
        runtime.helper.send.assert_called_once_with("привет", show=True)
        runtime.backend.shortcut.assert_not_called()
        runtime.close()

    def test_simulation_never_touches_the_helper(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Runtime(Path(directory) / "config.json", simulate=True)
        runtime.helper = mock.Mock()
        runtime.deliver_text("привет")
        runtime.helper.send.assert_not_called()
        runtime.close()
