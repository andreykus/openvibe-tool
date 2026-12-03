import io
import os
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from vibetool import voice_install, voice_models


class ModelCatalogueTests(unittest.TestCase):
    def test_catalogue_has_all_engines(self):
        models = voice_models.all_models()
        engines = {model["engine"] for model in models}
        self.assertEqual(engines, {"vosk", "sherpa", "gigaam"})
        self.assertTrue(all(model["url"].startswith("https://") for model in models
                            if model["engine"] != "gigaam"))
        self.assertTrue(all(not model.get("url") for model in models
                            if model["engine"] == "gigaam"))
        self.assertEqual(voice_models.get("missing"), None)


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name)

    def tearDown(self):
        self.directory.cleanup()

    def test_unsafe_path_is_rejected(self):
        with self.assertRaises(voice_install.InstallError):
            voice_install._safe_target(self.path, "../escape")

    def test_zip_is_extracted(self):
        archive = self.path / "model.zip"
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr("model/tokens.txt", "a 0\n")
        voice_install._extract_zip(archive, self.path / "out")
        self.assertEqual((self.path / "out" / "model" / "tokens.txt").read_text(), "a 0\n")

    def test_tar_is_extracted_without_links(self):
        archive = self.path / "model.tar.bz2"
        payload = b"a 0\n"
        with tarfile.open(archive, "w:bz2") as bundle:
            info = tarfile.TarInfo("model/tokens.txt")
            info.size = len(payload)
            bundle.addfile(info, io.BytesIO(payload))
            link = tarfile.TarInfo("model/link")
            link.type = tarfile.SYMTYPE
            link.linkname = "/etc/passwd"
            bundle.addfile(link)
        voice_install._extract_tar(archive, self.path / "out")
        self.assertEqual((self.path / "out" / "model" / "tokens.txt").read_text(), "a 0\n")
        self.assertFalse((self.path / "out" / "model" / "link").exists())


class InstalledStatusTests(unittest.TestCase):
    def test_installed_models_marks_existing_directories(self):
        with tempfile.TemporaryDirectory() as data:
            root = Path(data) / "vibetool" / "models"
            vosk = root / "vosk-model-small-ru-0.22"
            (vosk / "am").mkdir(parents=True)
            (vosk / "conf").mkdir()
            gigaam = root / "gigaam-v3-rnnt-onnx-int8"
            gigaam.mkdir(parents=True)
            (gigaam / "manifest.json").write_text("{}", encoding="utf-8")
            for part in ("encoder", "decoder", "joint"):
                (gigaam / ("v3_rnnt_%s.onnx" % part)).write_bytes(b"onnx")
            with mock.patch.dict(os.environ, {"XDG_DATA_HOME": data}):
                status = voice_install.status()
        marked = {model["id"]: model["installed"] for model in status["models"]}
        self.assertTrue(marked["vosk-small-ru"])
        self.assertTrue(marked["gigaam-v3-rnnt-onnx"])
        self.assertFalse(marked["sherpa-small-ru"])

    def test_unknown_model_is_rejected(self):
        installer = voice_install.Installer()
        with self.assertRaises(ValueError):
            installer.start("nope", lambda event: None)
