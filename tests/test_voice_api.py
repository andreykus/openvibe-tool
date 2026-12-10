import http.client
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path

from vibetool.runtime import Runtime
from vibetool.server import Server


class VoiceEndpointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.previous_home = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = self.temp.name
        self.runtime = Runtime(Path(self.temp.name) / "config.json", simulate=True)
        self.server = Server(self.runtime, 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.runtime.close()
        self.temp.cleanup()
        if self.previous_home is None:
            os.environ.pop("XDG_CONFIG_HOME", None)
        else:
            os.environ["XDG_CONFIG_HOME"] = self.previous_home

    def request(self, path, headers=None, method="GET", body=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        supplied = {"Host": "127.0.0.1:%d" % self.server.server_port}
        supplied.update(headers or {})
        connection.request(method, path, body, supplied)
        response = connection.getresponse()
        status, body = response.status, response.read()
        response_headers = dict(response.getheaders())
        connection.close()
        return status, body, response_headers

    def test_voice_snapshot_from_a_desktop_origin(self):
        # The OpenCode pill lives on oc://renderer: a cross-origin, cross-site read.
        status, raw, headers = self.request("/api/voice", {
            "Origin": "oc://renderer",
            "Sec-Fetch-Site": "cross-site",
        })
        self.assertEqual(status, 200)
        self.assertEqual(headers["Access-Control-Allow-Origin"], "*")
        self.assertEqual(json.loads(raw), {"state": "idle", "text": "", "error": None})

    def test_voice_snapshot_rejects_a_foreign_host(self):
        status, _, _ = self.request("/api/voice", {"Host": "evil.example:8765"})
        self.assertEqual(status, 403)

    def test_token_endpoint_still_refuses_a_foreign_origin(self):
        status, _, _ = self.request("/api/state", {"Origin": "oc://renderer"})
        self.assertEqual(status, 403)

    def test_claim_hands_the_transcript_over_once(self):
        voice = self.runtime.voice
        voice.result = "проверка связи"
        voice._state("ready")
        headers = {"Origin": "oc://renderer", "Content-Length": "0"}

        status, raw, response_headers = self.request("/api/voice/claim", headers, method="POST")
        self.assertEqual(status, 200)
        self.assertEqual(response_headers["Access-Control-Allow-Origin"], "*")
        self.assertEqual(json.loads(raw), {"text": "проверка связи"})
        self.assertEqual(voice.snapshot()["state"], "idle")

        status, raw, _ = self.request("/api/voice/claim", headers, method="POST")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw), {"text": None})

    def test_only_the_focused_window_may_claim(self):
        voice = self.runtime.voice
        voice.result = "первый"
        voice._state("ready")
        focus = json.dumps({"app": "opencode-desktop", "focused": True})
        status, _, _ = self.request("/api/focus", {"Content-Type": "application/json"},
                                    method="POST", body=focus)
        self.assertEqual(status, 200)

        status, raw, _ = self.request(
            "/api/voice/claim", {"Content-Type": "application/json"}, method="POST",
            body=json.dumps({"app": "opencode-tui"}))
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw), {"text": ""})
        self.assertEqual(voice.snapshot()["state"], "ready", "a background terminal must not consume it")

        status, raw, _ = self.request(
            "/api/voice/claim", {"Content-Type": "application/json"}, method="POST",
            body=json.dumps({"app": "opencode-desktop"}))
        self.assertEqual(json.loads(raw), {"text": "первый"})

        voice.result = "второй"
        voice._state("ready")
        blurred = json.dumps({"app": "opencode-desktop", "focused": False})
        self.request("/api/focus", {"Content-Type": "application/json"}, method="POST", body=blurred)
        status, raw, _ = self.request(
            "/api/voice/claim", {"Content-Type": "application/json"}, method="POST",
            body=json.dumps({"app": "opencode-tui"}))
        self.assertEqual(json.loads(raw), {"text": "второй"})


if __name__ == "__main__":
    unittest.main()
