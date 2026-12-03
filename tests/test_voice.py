import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from vibetool.config import default_config
from vibetool.events import EventBus
from vibetool.transcribe_worker import transcribe
from vibetool.voice import Voice


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.config = default_config()["voice"]
        self.voice = Voice(lambda: self.config, EventBus(), lambda text: None)

    def tearDown(self):
        self.voice.close()

    def transcribe_raw(self, command):
        self.config["command"] = command
        temporary = tempfile.TemporaryDirectory()
        raw_path = Path(temporary.name) / "audio.raw"
        raw_path.write_bytes(bytes(6400))
        self.voice.state = "recording"
        self.voice.temporary = temporary
        self.voice.raw_path = raw_path
        self.voice.record_settings = self.config.copy()
        self.voice.record_file = raw_path.open("ab")
        self.voice.stop()
        return temporary.name

    def test_external_command_wav_and_cleanup(self):
        code = ("import sys,wave; w=wave.open(sys.argv[1]); "
                "assert (w.getnchannels(),w.getframerate(),w.getsampwidth())==(1,16000,2); "
                "print('привет VibeTool')")
        directory = self.transcribe_raw([sys.executable, "-c", code, "{audio}"])
        self.voice.worker.join(timeout=3)
        self.assertEqual(self.voice.state, "ready")
        self.assertEqual(self.voice.result, "привет VibeTool")
        self.assertFalse(Path(directory).exists())

    def test_failed_backend_removes_audio(self):
        directory = self.transcribe_raw(["/nonexistent/vibetool-transcriber", "{audio}"])
        self.voice.worker.join(timeout=3)
        self.assertEqual(self.voice.state, "error")
        self.assertFalse(Path(directory).exists())

    def test_cancellation_kills_worker_and_deletes_audio(self):
        directory = self.transcribe_raw([sys.executable, "-c", "import time;time.sleep(10)", "{audio}"])
        deadline = time.monotonic() + 2
        while self.voice.process is None and time.monotonic() < deadline:
            time.sleep(.01)
        self.voice.cancel()
        self.voice.worker.join(timeout=3)
        self.assertEqual(self.voice.state, "idle")
        self.assertFalse(Path(directory).exists())

    def test_timeout(self):
        self.config["timeout_seconds"] = 1
        directory = self.transcribe_raw([sys.executable, "-c", "import time;time.sleep(10)", "{audio}"])
        self.voice.worker.join(timeout=4)
        self.assertEqual(self.voice.state, "error")
        self.assertFalse(Path(directory).exists())

    def test_missing_recorder_is_visible(self):
        with mock.patch("vibetool.voice.subprocess.Popen", side_effect=FileNotFoundError):
            self.voice.start()
        self.assertEqual(self.voice.state, "error")
        self.assertIsNone(self.voice.temporary)

    def test_whisper_missing_model(self):
        config = dict(self.config, backend="whisper", model_path="/nonexistent/model")
        with self.assertRaises(ValueError):
            transcribe("/nonexistent/audio", config)

    def test_api_missing_secret(self):
        config = dict(self.config, backend="api", api_key_env="VIBETOOL_TEST_MISSING_KEY")
        with mock.patch.dict(os.environ, {}, clear=True), self.assertRaises(ValueError):
            transcribe("/nonexistent/audio", config)

    def test_api_multipart_and_unicode(self):
        with tempfile.TemporaryDirectory() as directory:
            audio = Path(directory) / "audio.wav"
            audio.write_bytes(b"RIFF-test")
            config = dict(self.config, backend="api", language="zh")
            opener = mock.MagicMock()
            opener.open.return_value.__enter__.return_value.read.return_value = json.dumps({"text":"привет"}).encode()
            with mock.patch.dict(os.environ, {"VIBETOOL_API_KEY":"secret"}), \
                    mock.patch("urllib.request.build_opener", return_value=opener):
                result = transcribe(str(audio), config)
            self.assertEqual(result, "привет")
            request = opener.open.call_args[0][0]
            self.assertEqual(request.get_header("Authorization"), "Bearer secret")
            self.assertIn(b"RIFF-test", request.data)
            self.assertIn(b'name="language"', request.data)


if __name__ == "__main__":
    unittest.main()


class BackendMediatorTests(unittest.TestCase):
    def test_catalogue_declares_network_use(self):
        from vibetool import voice_backends
        described = {item["id"]: item for item in voice_backends.describe()}
        self.assertEqual(set(described), {"command", "vosk", "whisper", "sherpa", "gigaam", "api"})
        self.assertFalse(described["whisper"]["network"])
        self.assertFalse(described["command"]["network"])
        self.assertFalse(described["sherpa"]["network"])
        self.assertFalse(described["gigaam"]["network"])
        self.assertTrue(described["api"]["network"])

    def test_select_routes_by_backend_name(self):
        from vibetool import voice_backends
        self.assertEqual(voice_backends.select({"backend": "whisper"}).id, "whisper")
        self.assertEqual(voice_backends.select({"backend": "api"}).id, "api")

    def test_unknown_backend_rejected(self):
        from vibetool import voice_backends
        with self.assertRaises(ValueError):
            voice_backends.select({"backend": "telepathy"})

    def test_whisper_unavailable_without_model(self):
        from vibetool import voice_backends
        ok, reason = voice_backends.select({"backend": "whisper"}).available({"model_path": "/nope"})
        self.assertFalse(ok)
        self.assertIn("model", reason.lower())

    def test_api_reports_missing_credential(self):
        from vibetool import voice_backends
        ok, reason = voice_backends.select({"backend": "api"}).available(
            {"api_key_env": "VIBETOOL_MISSING_TEST_KEY"})
        self.assertFalse(ok)
        self.assertIn("credential", reason.lower())


class BackendNetworkTests(unittest.TestCase):
    def test_loopback_api_is_not_network(self):
        from vibetool import voice_backends
        backend = voice_backends.select({"backend": "api"})
        self.assertFalse(backend.uses_network({"api_url": "http://127.0.0.1:9000/v1/audio/transcriptions"}))
        self.assertFalse(backend.uses_network({"api_url": "http://localhost:9000/v1/audio/transcriptions"}))

    def test_remote_api_uses_network(self):
        from vibetool import voice_backends
        backend = voice_backends.select({"backend": "api"})
        self.assertTrue(backend.uses_network({"api_url": "https://api.example.com/v1/audio/transcriptions"}))

    def test_local_backends_never_use_network(self):
        from vibetool import voice_backends
        for name in ("whisper", "command"):
            self.assertFalse(voice_backends.select({"backend": name}).uses_network({}), name)


class SherpaBackendTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name)
        self.executable = self.path / "sherpa-onnx-offline"
        self.executable.write_text("#!/bin/sh\n", encoding="utf-8")
        self.executable.chmod(0o755)

    def tearDown(self):
        self.directory.cleanup()

    def config(self):
        return {"backend": "sherpa", "sherpa_executable": str(self.executable),
                "sherpa_model_dir": str(self.path), "timeout_seconds": 30}

    def test_missing_directory(self):
        from vibetool import voice_backends
        ok, reason = voice_backends.select({"backend": "sherpa"}).available(
            {"sherpa_executable": str(self.executable), "sherpa_model_dir": "/nope"})
        self.assertFalse(ok)
        self.assertIn("directory", reason.lower())

    def test_paraformer_layout(self):
        from vibetool import voice_backends
        (self.path / "tokens.txt").write_text("a 0\n", encoding="utf-8")
        (self.path / "model.onnx").write_bytes(b"0")
        ok, reason = voice_backends.select({"backend": "sherpa"}).available(self.config())
        self.assertTrue(ok, reason)

    def test_transducer_layout_requires_all_parts(self):
        from vibetool import voice_backends
        (self.path / "tokens.txt").write_text("a 0\n", encoding="utf-8")
        (self.path / "encoder.onnx").write_bytes(b"0")
        ok, _ = voice_backends.select({"backend": "sherpa"}).available(self.config())
        self.assertFalse(ok)
        (self.path / "decoder.onnx").write_bytes(b"0")
        (self.path / "joiner.onnx").write_bytes(b"0")
        ok, reason = voice_backends.select({"backend": "sherpa"}).available(self.config())
        self.assertTrue(ok, reason)

    def test_transcribe_parses_timestamped_output(self):
        from unittest import mock
        from vibetool import voice_backends
        (self.path / "tokens.txt").write_text("a 0\n", encoding="utf-8")
        (self.path / "model.onnx").write_bytes(b"0")
        completed = subprocess.CompletedProcess([], 0, stdout="0.00 -- 1.20: привет\n1.20 -- 2.00: мир\n", stderr="")
        audio = str(self.path / "audio.wav")
        Path(audio).write_bytes(b"RIFF")
        with mock.patch("vibetool.voice_backends.subprocess.run", return_value=completed) as run:
            text = voice_backends.select(self.config()).transcribe(audio, self.config())
        self.assertEqual(text, "привет мир")
        argv = run.call_args[0][0]
        self.assertIn("--paraformer=" + str(self.path / "model.onnx"), argv)
        self.assertIn(audio, argv)

    def test_transcribe_reads_json_output(self):
        from unittest import mock
        from vibetool import voice_backends
        (self.path / "tokens.txt").write_text("a 0\n", encoding="utf-8")
        (self.path / "model.onnx").write_bytes(b"0")
        completed = subprocess.CompletedProcess([], 0, stdout='{"text": " привет мир", "timestamps": []}\n', stderr="")
        with mock.patch("vibetool.voice_backends.subprocess.run", return_value=completed):
            text = voice_backends.select(self.config()).transcribe("/tmp/a.wav", self.config())
        self.assertEqual(text, "привет мир")

    def test_network_is_never_used(self):
        from vibetool import voice_backends
        self.assertFalse(voice_backends.select({"backend": "sherpa"}).uses_network({}))


class RecorderSelectionTests(unittest.TestCase):
    def test_prefers_parec_with_source(self):
        from vibetool.voice import recorder_argv
        with unittest.mock.patch("vibetool.voice.shutil.which",
                                 side_effect=lambda name: "/usr/bin/parec" if name == "parec" else None):
            self.assertEqual(recorder_argv({"source": "AU05"}),
                             ["parec", "--format=s16le", "--rate=16000", "--channels=1",
                              "--device=AU05"])

    def test_falls_back_to_pw_record(self):
        from vibetool.voice import recorder_argv
        with unittest.mock.patch("vibetool.voice.shutil.which",
                                 side_effect=lambda name: "/usr/bin/pw-record" if name == "pw-record" else None):
            argv = recorder_argv({"source": ""})
        self.assertEqual(argv[0], "pw-record")
        self.assertEqual(argv[-1], "-")
        self.assertIn("16000", argv)

    def test_blank_source_prefers_the_au05_microphone(self):
        from vibetool.voice import recorder_argv
        nodes = [
            {"info": {"props": {"media.class": "Audio/Source",
                                "node.name": "alsa_input.pci-0000_00_1f.3.analog-stereo",
                                "node.description": "Built-in Audio Analog Stereo"}}},
            {"info": {"props": {"media.class": "Audio/Source",
                                "node.name": "alsa_input.usb-AU05_AU05_202609081030-00.analog-stereo",
                                "node.description": "AU05 Analog Stereo"}}},
        ]
        which = lambda name: "/usr/bin/%s" % name if name in ("pw-record", "pw-dump") else None
        with mock.patch("vibetool.voice.shutil.which", side_effect=which), \
                mock.patch("vibetool.voice.subprocess.run", return_value=mock.Mock(stdout=json.dumps(nodes))):
            argv = recorder_argv({"source": ""})
        self.assertEqual(argv[argv.index("--target") + 1],
                         "alsa_input.usb-AU05_AU05_202609081030-00.analog-stereo")

    def test_pw_record_uses_target_for_source(self):
        from vibetool.voice import recorder_argv
        with unittest.mock.patch("vibetool.voice.shutil.which",
                                 side_effect=lambda name: "/usr/bin/pw-record" if name == "pw-record" else None):
            argv = recorder_argv({"source": "au05"})
        self.assertEqual(argv[argv.index("--target") + 1], "au05")

    def test_no_recorder_is_an_error(self):
        from vibetool.voice import recorder_argv
        with unittest.mock.patch("vibetool.voice.shutil.which", return_value=None):
            with self.assertRaises(ValueError):
                recorder_argv({"source": ""})


class VoskBackendTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name)
        self.python = self.path / "python"
        self.python.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        self.python.chmod(0o755)
        self.model = self.path / "model"
        (self.model / "am").mkdir(parents=True)
        (self.model / "conf").mkdir()

    def tearDown(self):
        self.directory.cleanup()

    def config(self):
        return {"backend": "vosk", "vosk_python": str(self.python),
                "vosk_model": str(self.model), "timeout_seconds": 30}

    def test_available_with_python_and_model(self):
        from vibetool import voice_backends
        ok, reason = voice_backends.select(self.config()).available(self.config())
        self.assertTrue(ok, reason)

    def test_missing_model_is_reported(self):
        from vibetool import voice_backends
        config = self.config()
        config["vosk_model"] = str(self.path / "nope")
        ok, reason = voice_backends.select(config).available(config)
        self.assertFalse(ok)
        self.assertIn("model", reason.lower())

    def test_transcribe_passes_the_model_and_audio(self):
        from unittest import mock
        from vibetool import voice_backends
        completed = subprocess.CompletedProcess([], 0, stdout="привет\n", stderr="")
        with mock.patch("vibetool.voice_backends.subprocess.run", return_value=completed) as run:
            text = voice_backends.select(self.config()).transcribe("/tmp/a.wav", self.config())
        self.assertEqual(text, "привет")
        argv = run.call_args[0][0]
        self.assertEqual(argv[0], str(self.python))
        self.assertEqual(argv[-2:], [str(self.model), "/tmp/a.wav"])

    def test_vosk_is_offline(self):
        from vibetool import voice_backends
        self.assertFalse(voice_backends.select({"backend": "vosk"}).uses_network({}))


class GigaAMBackendTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name)
        self.model = self.path / "model"
        self.model.mkdir()
        for part in ("encoder", "decoder", "joint"):
            (self.model / ("v3_rnnt_%s.onnx" % part)).write_bytes(b"onnx")
        (self.model / "manifest.json").write_text('{"vocabulary": ["а"]}',
                                                  encoding="utf-8")
        self.python = self.path / "python"
        self.python.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        self.python.chmod(0o755)

    def tearDown(self):
        self.directory.cleanup()

    def config(self, **values):
        config = {"backend": "gigaam", "gigaam_python": str(self.python),
                  "gigaam_model": str(self.model), "gigaam_mode": "onnx",
                  "gigaam_device": "cpu", "timeout_seconds": 30}
        config.update(values)
        return config

    def test_available_with_worker_and_onnx_layout(self):
        from unittest import mock
        from vibetool import voice_backends
        with mock.patch.object(voice_backends, "python_has_modules", return_value=True):
            ok, reason = voice_backends.select(self.config()).available(self.config())
        self.assertTrue(ok, reason)

    def test_missing_onnx_part_is_reported(self):
        from unittest import mock
        from vibetool import voice_backends
        (self.model / "v3_rnnt_joint.onnx").unlink()
        with mock.patch.object(voice_backends, "python_has_modules", return_value=True):
            ok, reason = voice_backends.select(self.config()).available(self.config())
        self.assertFalse(ok)
        self.assertIn("joint", reason.lower())

    def test_transcribe_runs_the_worker(self):
        from unittest import mock
        from vibetool import voice_backends
        completed = subprocess.CompletedProcess([], 0, stdout="привет\n", stderr="")
        with mock.patch.object(voice_backends, "python_has_modules", return_value=True), \
                mock.patch.object(voice_backends.subprocess, "run", return_value=completed) as run:
            text = voice_backends.select(self.config()).transcribe("/tmp/a.wav", self.config())
        self.assertEqual(text, "привет")
        argv = run.call_args[0][0]
        self.assertEqual(argv[0], str(self.python))
        self.assertIn("--mode", argv)
        self.assertEqual(argv[argv.index("--mode") + 1], "onnx")
        self.assertEqual(argv[-1], "/tmp/a.wav")

    def test_cuda_failure_retries_once_on_cpu(self):
        from unittest import mock
        from vibetool import voice_backends
        failed = subprocess.CompletedProcess([], 3, stdout="", stderr="")
        succeeded = subprocess.CompletedProcess([], 0, stdout="ок\n", stderr="")
        config = self.config(gigaam_device="cuda")
        with mock.patch.object(voice_backends, "python_has_modules", return_value=True), \
                mock.patch.object(voice_backends.subprocess, "run",
                                  side_effect=[failed, succeeded]) as run:
            text = voice_backends.select(config).transcribe("/tmp/a.wav", config)
        self.assertEqual(text, "ок")
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args[0][0][run.call_args[0][0].index("--device") + 1], "cpu")

    def test_gigaam_is_offline(self):
        from vibetool import voice_backends
        self.assertFalse(voice_backends.select({"backend": "gigaam"}).uses_network({}))
