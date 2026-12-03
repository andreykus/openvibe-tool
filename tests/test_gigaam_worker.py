import importlib.util
import json
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "gigaam_worker.py"
SPEC = importlib.util.spec_from_file_location("gigaam_worker", SCRIPT)
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)


CONFIG = """\
model_name: v3_rnnt
sample_rate: 16000
preprocessor:
  features: 64
  win_length: 320
  hop_length: 160
  mel_scale: htk
  n_fft: 320
  mel_norm: null
  center: false
encoder:
  feat_in: 64
head:
  decoder:
    pred_hidden: 320
    pred_rnn_layers: 1
    num_classes: 34
decoding:
  vocabulary:
  - ' '
  - а
  - б
"""


class ManifestTests(unittest.TestCase):
    def test_reads_vocabulary_and_frontend_from_yaml(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "v3_rnnt.yaml").write_text(CONFIG, encoding="utf-8")
            config = worker.manifest_from_yaml(root)
        self.assertEqual(config["model"], "v3_rnnt")
        self.assertEqual(config["vocabulary"], [" ", "а", "б"])
        self.assertEqual(config["blank_id"], 33)
        self.assertEqual(config["preprocessor"]["features"], 64)
        self.assertFalse(config["preprocessor"]["center"])
        self.assertEqual(config["decoder"], {"layers": 1, "hidden": 320})

    def test_prefers_manifest_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "manifest.json").write_text(json.dumps({
                "model": "v3_rnnt", "vocabulary": ["а"], "blank_id": 1,
            }), encoding="utf-8")
            self.assertEqual(worker.load_manifest(root)["blank_id"], 1)

    def test_rejects_a_config_without_vocabulary(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "v3_rnnt.yaml").write_text("model_name: v3_rnnt\n", encoding="utf-8")
            with self.assertRaises(SystemExit):
                worker.manifest_from_yaml(root)


class FeatureTests(unittest.TestCase):
    def config(self):
        return {
            "sample_rate": 16000,
            "preprocessor": {
                "features": 64, "win_length": 320, "hop_length": 160, "n_fft": 320,
                "center": False, "f_min": 0, "f_max": 8000.0,
                "mel_scale": "htk", "mel_norm": None,
            },
        }

    def test_shape_matches_the_reference_framing(self):
        audio = np.zeros(16000, dtype=np.float32)
        result = worker.features(audio, self.config())
        self.assertEqual(result.shape, (1, 64, (16000 - 320) // 160 + 1))
        self.assertTrue(np.isfinite(result).all())

    def test_pads_audio_shorter_than_one_window(self):
        result = worker.features(np.ones(100, dtype=np.float32), self.config())
        self.assertEqual(result.shape, (1, 64, 1))


class AudioTests(unittest.TestCase):
    def test_reads_the_daemon_wav_format(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audio.wav"
            with wave.open(str(path), "wb") as output:
                output.setnchannels(1)
                output.setsampwidth(2)
                output.setframerate(16000)
                output.writeframes(np.array([0, 16384, -32768], dtype="<i2").tobytes())
            audio = worker.read_audio(path, 16000)
        self.assertEqual(audio.shape, (3,))
        self.assertAlmostEqual(float(audio[1]), 0.5, places=4)
        self.assertAlmostEqual(float(audio[2]), -1.0, places=4)

    def test_missing_audio_is_a_clear_failure(self):
        with self.assertRaises(SystemExit) as raised:
            worker.main(["--model", ".", "--audio", "/nonexistent/audio.wav"])
        self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
