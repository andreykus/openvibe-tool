import io
import json
import os
import struct
import tempfile
import time
import unittest
import wave
from unittest import mock

from vibetool import audio_devices, callrec
from vibetool.config import default_config, migrate, validate


def tone(seconds, value=8000):
    frames = int(audio_devices.RATE * seconds)
    return struct.pack("<%dh" % frames, *([value] * frames))


class _FakeProcess:
    def __init__(self, data):
        self.stdout = io.BytesIO(data)
        self.pid = 0
        self._done = True

    def poll(self):
        return 0 if self._done else None


def _fake_popen(argv, **kwargs):
    return _FakeProcess(tone(0.2))


class MixTests(unittest.TestCase):
    def test_mix_sums_and_saturates(self):
        left = struct.pack("<3h", 100, 200, -1000)
        right = struct.pack("<3h", 50, -300, -32600)
        mixed = struct.unpack("<3h", callrec.mix_s16(left, right))
        self.assertEqual(mixed, (150, -100, -32768))

    def test_mix_uses_the_shorter_stream(self):
        self.assertEqual(callrec.mix_s16(b"\1\0\2\0", b"\1\0"), b"\2\0")
        self.assertEqual(callrec.mix_s16(b"", b"\1\0"), b"")


class LevelTests(unittest.TestCase):
    def test_level_of_silence_is_none(self):
        self.assertIsNone(audio_devices.level_dbfs(b"\0\0" * 100))
        self.assertIsNone(audio_devices.level_dbfs(b""))

    def test_level_of_a_tone(self):
        level = audio_devices.level_dbfs(tone(0.1, 1000))
        self.assertAlmostEqual(level, -30.3, places=1)

    def test_odd_bytes_are_ignored(self):
        self.assertIsNotNone(audio_devices.level_dbfs(tone(0.01, 1000) + b"\1"))


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"XDG_DATA_HOME": self.temp.name})
        self.env.start()
        self.bus = mock.Mock()
        self.engine = callrec.CallRecorder(
            lambda: {"source": "", "sink": "", "max_seconds": 10800,
                     "backend": "", "auto_transcribe": False, "beep": False},
            lambda: {"voice": {"backend": "gigaam"}}, self.bus)
        self.recording_id = "20261209-181500-a1b2c3"

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def _recording(self, status="ready", transcript="привет"):
        root = callrec.calls_dir()
        wav = root / (self.recording_id + ".wav")
        with wave.open(str(wav), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(16000)
            output.writeframes(b"\0\0" * 16000)
        (root / (self.recording_id + ".json")).write_text(json.dumps({
            "id": self.recording_id, "name": "Созвон", "created_at": 1,
            "duration_ms": 1000, "size_bytes": wav.stat().st_size, "status": status,
            "transcript": transcript, "backend": "gigaam", "error": "",
        }), encoding="utf-8")
        return root

    def test_list_rename_delete(self):
        self._recording()
        items = self.engine.calls()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["name"], "Созвон")
        self.assertTrue(items[0]["audio"].endswith("/audio"))
        self.engine.rename(self.recording_id, "Планёрка")
        self.assertEqual(self.engine.calls()[0]["name"], "Планёрка")
        self.engine.delete(self.recording_id)
        self.assertEqual(self.engine.calls(), [])

    def test_invalid_name_and_id(self):
        self._recording()
        for name in ("", "   ", "x" * 101):
            with self.assertRaises(ValueError):
                self.engine.rename(self.recording_id, name)
        with self.assertRaises(ValueError):
            self.engine.get("../config")
        with self.assertRaises(ValueError):
            self.engine.get("20991231-000000-ffffff")

    def test_recovery_finalises_raw_audio(self):
        root = self._recording(status="recording", transcript="")
        raw = root / (self.recording_id + ".raw")
        raw.write_bytes(tone(0.3))
        self.engine.recover()
        meta = self.engine.get(self.recording_id)
        self.assertEqual(meta["status"], "recovered")
        self.assertGreater(meta["duration_ms"], 0)
        self.assertTrue((root / (self.recording_id + ".wav")).exists())
        self.assertFalse(raw.exists())

    def test_recovery_marks_missing_audio_as_error(self):
        root = self._recording(status="recording", transcript="")
        (root / (self.recording_id + ".wav")).unlink()
        self.engine.recover()
        meta = self.engine.get(self.recording_id)
        self.assertEqual(meta["status"], "error")
        self.assertTrue(meta["error"])

    def test_start_requires_pulse_tools(self):
        with mock.patch("vibetool.audio_devices.available", return_value=False):
            with self.assertRaises(ValueError):
                self.engine.start()

    def test_recorder_argv_targets_the_monitor(self):
        argv = audio_devices.recorder_argv("alsa_output.pci.monitor")
        self.assertEqual(argv[0], "parec")
        self.assertIn("--device=alsa_output.pci.monitor", argv)
        self.assertIn("--rate=16000", argv)
        self.assertIn("--channels=1", argv)

    def test_retry_starts_transcription(self):
        self._recording(status="ready", transcript="")
        with mock.patch("vibetool.callrec.subprocess.run") as run:
            run.return_value = mock.Mock(returncode=0, stdout="текст\n")
            meta = self.engine.retry(self.recording_id)
            self.assertEqual(meta["status"], "transcribing")
            for _ in range(100):
                item = self.engine.get(self.recording_id)
                if item["status"] != "transcribing":
                    break
                time.sleep(0.01)
        self.assertEqual(item["status"], "ready")
        self.assertEqual(item["transcript"], "текст")

    def test_double_start_is_busy(self):
        with mock.patch("vibetool.audio_devices.available", return_value=True), \
                mock.patch("vibetool.audio_devices.resolve", return_value={
                    "mic": {"name": "mic", "description": "Mic", "default": True},
                    "system": {"name": "sink.monitor", "description": "Monitor",
                               "default": True, "sink": "sink", "monitor": "sink.monitor"}}), \
                mock.patch("vibetool.callrec.subprocess.Popen", side_effect=_fake_popen), \
                mock.patch("vibetool.callrec.terminate"):
            self.engine.start()
            with self.assertRaises(ValueError):
                self.engine.start()
            self.engine.stop()
        self.assertEqual(len(self.engine.calls()), 1)

    def test_beep_plays_cues_only_when_enabled(self):
        enabled = callrec.CallRecorder(
            lambda: {"source": "", "sink": "", "max_seconds": 10800,
                     "backend": "", "auto_transcribe": False, "beep": True},
            lambda: {"voice": {"backend": "gigaam"}}, mock.Mock())
        with mock.patch("vibetool.audio_devices.available", return_value=True), \
                mock.patch("vibetool.audio_devices.resolve", return_value={
                    "mic": {"name": "mic", "description": "Mic", "default": True},
                    "system": {"name": "sink.monitor", "description": "Monitor",
                               "default": True, "sink": "sink", "monitor": "sink.monitor"}}), \
                mock.patch("vibetool.callrec.subprocess.Popen", side_effect=_fake_popen), \
                mock.patch("vibetool.callrec.terminate"), \
                mock.patch("vibetool.callrec.cue") as played:
            enabled.start()
            enabled.stop()
        self.assertEqual([call.args[0] for call in played.call_args_list], ["start", "stop"])

    def test_start_stop_mixes_both_streams(self):
        class FakeProcess:
            def __init__(self, data):
                self.stdout = io.BytesIO(data)
                self.pid = 0
                self._done = False

            def poll(self):
                return 0 if self._done else None

        chunks = tone(0.2)

        def fake_popen(argv, **kwargs):
            process = FakeProcess(chunks)
            process._done = True
            return process

        with mock.patch("vibetool.audio_devices.available", return_value=True), \
                mock.patch("vibetool.audio_devices.resolve", return_value={
                    "mic": {"name": "mic", "description": "Mic", "default": True},
                    "system": {"name": "sink.monitor", "description": "Monitor",
                               "default": True, "sink": "sink", "monitor": "sink.monitor"}}), \
                mock.patch("vibetool.callrec.subprocess.Popen", side_effect=fake_popen), \
                mock.patch("vibetool.callrec.terminate"), \
                mock.patch("vibetool.callrec.subprocess.run") as run:
            self.engine.start()
            self.assertEqual(self.engine.state, "recording")
            self.engine.stop()
        run.assert_not_called()
        self.assertEqual(self.engine.state, "idle")
        items = self.engine.calls()
        self.assertEqual(len(items), 1)
        self.assertGreater(items[0]["duration_ms"], 0)
        self.assertEqual(items[0]["status"], "ready")
        self.assertEqual(items[0]["sources"]["system"]["monitor"], "sink.monitor")
        self.assertGreater(items[0]["levels"]["mic"], -50)
        self.assertGreater(items[0]["levels"]["system"], -50)


class ProbeTests(unittest.TestCase):
    def test_probe_reports_silence_and_suggests_a_live_source(self):
        with mock.patch("vibetool.audio_devices.available", return_value=True), \
                mock.patch("vibetool.audio_devices.resolve", return_value={
                "mic": {"name": "quiet-mic", "description": "Quiet", "default": False},
                "system": {"name": "sink.monitor", "description": "Monitor",
                           "default": True, "sink": "sink", "monitor": "sink.monitor"}}), \
                mock.patch("vibetool.audio_devices.capture", side_effect=lambda device, seconds: (
                    tone(0.1) if device in ("sink.monitor", "good-mic") else b"\0\0" * 100)), \
                mock.patch("vibetool.audio_devices._alternatives", return_value=[
                    {"name": "good-mic", "description": "Good", "preferred": True}]):
            result = audio_devices.probe("quiet-mic", "sink")
        self.assertFalse(result["mic"]["ok"])
        self.assertTrue(result["system"]["ok"])
        self.assertEqual(result["suggestions"][0]["name"], "good-mic")
        self.assertEqual(result["suggestions"][0]["kind"], "source")


class ConfigTests(unittest.TestCase):
    def test_defaults_and_migration(self):
        config = default_config()
        self.assertEqual(config["callrec"]["max_seconds"], 10800)
        self.assertTrue(config["callrec"]["beep"])
        config.pop("callrec")
        self.assertIn("callrec", migrate(config))

    def test_schema_rejects_bad_values(self):
        for patch in ({"max_seconds": 10}, {"backend": "magic"}, {"beep": "yes"},
                      {"unknown": 1}, {"source": 1}):
            config = default_config()
            config["callrec"].update(patch)
            with self.assertRaises(ValueError):
                validate(config)

    def test_action_and_rotation(self):
        config = default_config()
        config["profiles"]["default"]["layers"][0]["bindings"]["top"] = {
            "single": {"type": "callrec", "operation": "toggle"}}
        validate(config)
        config["profiles"]["default"]["layers"][0]["bindings"]["top"] = {
            "single": {"type": "callrec", "operation": "bad"}}
        with self.assertRaises(ValueError):
            validate(config)
        config = default_config()
        config["profiles"]["default"]["layers"][0]["bindings"]["cw"] = {
            "single": {"type": "callrec", "operation": "toggle"}}
        with self.assertRaises(ValueError):
            validate(config)


if __name__ == "__main__":
    unittest.main()
