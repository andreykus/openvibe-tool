import json
import os
import tempfile
import unittest
import wave
from unittest import mock

from vibetool import dictaphone


class RecordingStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"XDG_DATA_HOME": self.temp.name})
        self.env.start()
        self.engine = dictaphone.Dictaphone(
            lambda: {"backend": "", "max_seconds": 10800, "auto_transcribe": True},
            lambda: {"voice": {"backend": "gigaam", "timeout_seconds": 180}},
            mock.Mock())

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def _recording(self, recording_id="20261204-010203-abcdef"):
        root = dictaphone.recordings_dir()
        wav = root / (recording_id + ".wav")
        with wave.open(str(wav), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(16000)
            output.writeframes(b"\0\0" * 16000)
        (root / (recording_id + ".json")).write_text(json.dumps({
            "id": recording_id, "name": "Test", "created_at": 1, "duration_ms": 1000,
            "size_bytes": wav.stat().st_size, "status": "ready",
            "transcript": "привет", "backend": "gigaam", "error": "",
        }), encoding="utf-8")
        return root

    def test_list_rename_delete(self):
        self._recording()
        items = self.engine.recordings()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["name"], "Test")
        self.engine.rename(items[0]["id"], "Новое имя")
        self.assertEqual(self.engine.recordings()[0]["name"], "Новое имя")
        self.engine.delete(items[0]["id"])
        self.assertEqual(self.engine.recordings(), [])

    def test_invalid_id_is_rejected(self):
        with self.assertRaises(ValueError):
            self.engine.get("../config")


class ConfigTests(unittest.TestCase):
    def test_defaults_and_migration(self):
        from vibetool.config import default_config, migrate
        config = default_config()
        self.assertEqual(config["dictaphone"]["max_seconds"], 10800)
        config.pop("dictaphone")
        self.assertIn("dictaphone", migrate(config))


if __name__ == "__main__":
    unittest.main()
