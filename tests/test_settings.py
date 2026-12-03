import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

from vibetool import i18n
from vibetool.settings import SettingsStore, defaults, validate


class SettingsStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp()
        self.path = Path(self.directory) / "settings.json"

    def tearDown(self):
        import shutil
        shutil.rmtree(self.directory, ignore_errors=True)

    def test_defaults_follow_system_locale(self):
        value = defaults()
        self.assertEqual(value["version"], 1)
        self.assertIn(value["language"], i18n.available())

    def test_default_language_is_project_language_for_unknown_locale(self):
        old = dict(os.environ)
        try:
            os.environ.pop("LC_ALL", None)
            os.environ.pop("LC_MESSAGES", None)
            os.environ["LANG"] = "de_DE.UTF-8"
            self.assertEqual(defaults()["language"], "ru")
        finally:
            os.environ.clear()
            os.environ.update(old)

    def test_missing_file_uses_defaults_without_creating(self):
        store = SettingsStore(self.path)
        self.assertFalse(self.path.exists())
        self.assertIsNone(store.error)

    def test_save_is_atomic_and_private(self):
        store = SettingsStore(self.path)
        store.save({"version": 1, "language": "en"})
        store.save({"version": 1, "language": "ru"})
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["language"], "ru")
        mode = stat.S_IMODE(self.path.stat().st_mode)
        self.assertEqual(mode, 0o600)
        self.assertEqual([p.name for p in self.path.parent.iterdir() if p.name.startswith(".settings-")], [])
        self.assertTrue(Path(str(self.path) + ".bak").exists())

    def test_reload_keeps_language(self):
        SettingsStore(self.path).set_language("ru")
        self.assertEqual(SettingsStore(self.path).value["language"], "ru")

    def test_theme_round_trip(self):
        store = SettingsStore(self.path)
        self.assertEqual(store.value.get("theme", "dark"), "dark")
        self.assertEqual(store.set_theme("light"), "light")
        self.assertEqual(SettingsStore(self.path).value["theme"], "light")

    def test_invalid_theme_rejected(self):
        with self.assertRaises(ValueError):
            SettingsStore(self.path).set_theme("neon")

    def test_invalid_language_rejected(self):
        with self.assertRaises(ValueError):
            SettingsStore(self.path).save({"version": 1, "language": "de"})

    def test_extra_field_rejected(self):
        with self.assertRaises(ValueError):
            validate({"version": 1, "language": "ru", "hack": True})

    def test_corrupt_file_preserved(self):
        self.path.write_text("{not json", encoding="utf-8")
        store = SettingsStore(self.path)
        self.assertIsNotNone(store.error)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{not json")

    def test_failed_write_does_not_change_value(self):
        store = SettingsStore(self.path)
        store.set_language("en")
        with self.assertRaises(ValueError):
            store.set_language("de")
        self.assertEqual(store.value["language"], "en")


if __name__ == "__main__":
    unittest.main()


class SettingsAPITests(unittest.TestCase):
    def setUp(self):
        import http.client
        import threading
        from pathlib import Path
        from vibetool.runtime import Runtime
        from vibetool.server import Server

        self.temp = tempfile.TemporaryDirectory()
        self.previous_home = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = self.temp.name
        self.config_path = Path(self.temp.name) / "config.json"
        self.runtime = Runtime(self.config_path, simulate=True)
        self.server = Server(self.runtime, 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_port
        self.http = http.client

    def tearDown(self):
        i18n.reset()
        self.server.shutdown()
        self.server.server_close()
        self.runtime.close()
        self.temp.cleanup()
        if self.previous_home is None:
            os.environ.pop("XDG_CONFIG_HOME", None)
        else:
            os.environ["XDG_CONFIG_HOME"] = self.previous_home

    def request(self, path, body=None, method="GET", headers=None):
        connection = self.http.HTTPConnection("127.0.0.1", self.port, timeout=3)
        supplied = {"Host": "127.0.0.1:%d" % self.port}
        if body is not None:
            supplied["Content-Type"] = "application/json"
        supplied.update(headers or {})
        connection.request(method, path, json.dumps(body) if body is not None else None, supplied)
        response = connection.getresponse()
        status, raw = response.status, response.read()
        connection.close()
        return status, raw

    def token(self):
        return json.loads(self.request("/api/state")[1])["token"]

    def test_settings_shape(self):
        status, raw = self.request("/api/settings")
        self.assertEqual(status, 200)
        payload = json.loads(raw)
        self.assertEqual(payload["available"], ["en", "ru", "zh"])
        self.assertIn(payload["language"], payload["available"])
        self.assertIn(payload["source"], ("settings", "default"))

    def test_put_requires_token(self):
        status, _ = self.request("/api/settings", {"language": "en"}, "PUT")
        self.assertEqual(status, 403)

    def test_put_rejects_extra_fields_and_unknown_language(self):
        token = self.token()
        headers = {"X-VibeTool-Token": token}
        status, _ = self.request("/api/settings", {"language": "en", "x": 1}, "PUT", headers)
        self.assertEqual(status, 400)
        status, _ = self.request("/api/settings", {"language": "de"}, "PUT", headers)
        self.assertEqual(status, 400)

    def test_put_persists_and_does_not_touch_deck_config(self):
        token = self.token()
        headers = {"X-VibeTool-Token": token}
        before = (self.config_path.exists(), self.config_path.stat().st_mtime
                  if self.config_path.exists() else None)
        status, raw = self.request("/api/settings", {"language": "en"}, "PUT", headers)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["language"], "en")
        saved = json.loads((Path(self.temp.name) / "vibetool" / "settings.json").read_text())
        self.assertEqual(saved["language"], "en")
        after = (self.config_path.exists(), self.config_path.stat().st_mtime
                 if self.config_path.exists() else None)
        self.assertEqual(before, after)
        state = json.loads(self.request("/api/state")[1])
        self.assertEqual(state["language"], "en")
        self.assertEqual(i18n.current(), "en")

    def test_language_switch_applies_to_next_message(self):
        token = self.token()
        headers = {"X-VibeTool-Token": token}
        self.assertEqual(self.request("/api/settings", {"language": "en"}, "PUT", headers)[0], 200)
        english = json.loads(
            (Path(__file__).resolve().parent.parent / "locales" / "en.json").read_text(encoding="utf-8"))
        self.assertEqual(i18n.t("msg.text.copied"), english["msg.text.copied"])
        self.assertEqual(self.request("/api/settings", {"language": "ru"}, "PUT", headers)[0], 200)
        russian = json.loads(
            (Path(__file__).resolve().parent.parent / "locales" / "ru.json").read_text(encoding="utf-8"))
        self.assertEqual(i18n.t("msg.text.copied"), russian["msg.text.copied"])
        self.assertNotEqual(english["msg.text.copied"], russian["msg.text.copied"])

    def test_theme_setting_via_api(self):
        token = self.token()
        headers = {"X-VibeTool-Token": token}
        status, raw = self.request("/api/settings", {"theme": "light"}, "PUT", headers)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["theme"], "light")
        saved = json.loads((Path(self.temp.name) / "vibetool" / "settings.json").read_text())
        self.assertEqual(saved["theme"], "light")
        self.assertEqual(json.loads(self.request("/api/settings")[1])["theme"], "light")

    def test_catalog_is_served_and_traversal_refused(self):
        status, raw = self.request("/locales/ru.json")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw), json.loads(
            (Path(__file__).resolve().parent.parent / "locales" / "ru.json").read_text(encoding="utf-8")))
        for path in ("/locales/../config.json", "/locales/missing.json", "/locales/..%2fconfig.json"):
            self.assertEqual(self.request(path)[0], 404, path)
