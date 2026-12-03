"""On-demand installation of offline speech engines and their models.

The package ships no models. The UI lists the catalogue in ``voice_models``;
the user picks an entry and the daemon downloads exactly that archive,
unpacks it under ``$XDG_DATA_HOME/vibetool`` and verifies the result. Downloads
are user-initiated and pinned to fixed HTTPS URLs; no user-supplied URL is
accepted. Recognition itself never imports this module.
"""
import os
import shutil
import subprocess
import tarfile
import tempfile
import threading
import urllib.request
import zipfile
from pathlib import Path

from . import voice_backends, voice_models

SHERPA_VERSION = "2.0.3"
SHERPA_BINARY_URL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/v%s/"
    "sherpa-onnx-v%s-linux-x64-shared-no-tts.tar.bz2" % (SHERPA_VERSION, SHERPA_VERSION)
)


class InstallError(RuntimeError):
    pass


def _download(url, destination, progress):
    request = urllib.request.Request(url, headers={"User-Agent": "VibeTool/voice-install"})
    with urllib.request.urlopen(request, timeout=60) as response:
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        with destination.open("wb") as target:
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                target.write(chunk)
                done += len(chunk)
                if total:
                    progress(min(99, int(done * 100 / total)))
    if destination.stat().st_size == 0:
        raise InstallError("download was empty")


def _safe_target(root, name):
    target = (root / name).resolve()
    if root.resolve() not in target.parents and target != root.resolve():
        raise InstallError("archive contains an unsafe path")
    return target


def _extract_zip(archive, destination):
    with zipfile.ZipFile(archive) as bundle:
        for name in bundle.namelist():
            _safe_target(destination, name)
        bundle.extractall(destination)


def _extract_tar(archive, destination):
    with tarfile.open(archive, "r:bz2") as bundle:
        members = []
        for member in bundle.getmembers():
            if member.issym() or member.islnk():
                continue
            _safe_target(destination, member.name)
            members.append(member)
        bundle.extractall(destination, members=members)


def _run(argv, timeout=600):
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=timeout, text=True,
                            encoding="utf-8", errors="replace")
    if result.returncode:
        raise InstallError("command failed: %s" % Path(argv[0]).name)
    return result


def _ensure_vosk_runtime(progress):
    existing = voice_backends.discover_vosk_python()
    if existing:
        return Path(existing)
    python = voice_backends.default_vosk_python()
    if voice_backends.python_has_vosk(str(python)):
        return python
    progress(45, "Preparing the Vosk runtime")
    venv = python.parent.parent
    venv.parent.mkdir(parents=True, exist_ok=True)
    uv = shutil.which("uv")
    if uv:
        _run([uv, "venv", "--clear", str(venv)])
        progress(55, "Installing Vosk")
        _run([uv, "pip", "install", "--python", str(python), "vosk"])
    else:
        _run([shutil.which("python3") or "python3", "-m", "venv", str(venv)])
        progress(55, "Installing Vosk")
        _run([str(venv / "bin" / "pip"), "install", "vosk"])
    if not voice_backends.python_has_vosk(str(python)):
        raise InstallError("Vosk could not be installed")
    return python


def _ensure_sherpa_binary(progress):
    binary = voice_backends.default_sherpa_binary()
    if os.access(str(binary), os.X_OK):
        return binary
    progress(2, "Downloading sherpa-onnx")
    with tempfile.TemporaryDirectory(prefix="vibetool-sherpa-") as temporary:
        archive = Path(temporary) / "sherpa.tar.bz2"
        _download(SHERPA_BINARY_URL, archive,
                  lambda value: progress(2 + value * 15 // 100, "Downloading sherpa-onnx"))
        unpacked = Path(temporary) / "cli"
        unpacked.mkdir()
        _extract_tar(archive, unpacked)
        roots = [item for item in unpacked.iterdir() if item.is_dir()]
        root = roots[0] if len(roots) == 1 else unpacked
        found = root / "bin" / "sherpa-onnx-offline"
        if not found.is_file():
            raise InstallError("sherpa-onnx binary is missing from the archive")
        destination = binary.parent.parent
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(root / "bin", destination / "bin")
        if (root / "lib").is_dir():
            shutil.copytree(root / "lib", destination / "lib")
        binary.chmod(0o755)
    return binary


def _prune_sherpa(directory):
    for heavy, light in (("encoder.onnx", "encoder.int8.onnx"),
                         ("joiner.onnx", "joiner.int8.onnx")):
        if (directory / light).is_file() and (directory / heavy).is_file():
            (directory / heavy).unlink()


def _verify_sherpa(binary, directory):
    samples = sorted((directory / "test_wavs").glob("*.wav"))
    if not samples:
        return
    encoder = next(directory.glob("encoder*.int8.onnx"), directory / "encoder.onnx")
    joiner = next(directory.glob("joiner*.int8.onnx"), directory / "joiner.onnx")
    result = _run([str(binary), "--tokens=%s" % (directory / "tokens.txt"),
                   "--encoder=%s" % encoder, "--decoder=%s" % (directory / "decoder.onnx"),
                   "--joiner=%s" % joiner, str(samples[0])], timeout=90)
    if "text" not in result.stdout:
        raise InstallError("sherpa-onnx returned no text")


def _install(model, progress):
    engine = model["engine"]
    models = voice_backends.data_dir() / "models"
    models.mkdir(parents=True, exist_ok=True)
    directory = models / model["dir"]
    if engine == "vosk":
        python = _ensure_vosk_runtime(progress)
        if not (directory / "am").is_dir():
            progress(15, "Downloading %s" % model["label"])
            with tempfile.TemporaryDirectory(prefix="vibetool-vosk-") as temporary:
                archive = Path(temporary) / "model.zip"
                _download(model["url"], archive,
                          lambda value: progress(15 + value * 65 // 100, "Downloading %s" % model["label"]))
                progress(82, "Unpacking %s" % model["label"])
                _extract_zip(archive, models)
        if not (directory / "am").is_dir():
            raise InstallError("the Vosk model archive has an unexpected layout")
        progress(95, "Checking the Vosk model")
        return {"backend": "vosk", "vosk_python": str(python), "vosk_model": str(directory)}
    if engine == "gigaam":
        if (directory / "manifest.json").is_file() or any(directory.glob("*.yaml")):
            return {"backend": "gigaam", "gigaam_model": str(directory),
                    "gigaam_python": voice_backends.discover_gigaam_python("onnx")}
        raise InstallError("GigaAM model download is not configured")
    if engine == "sherpa":
        binary = _ensure_sherpa_binary(progress)
        if not (directory / "tokens.txt").is_file():
            progress(20, "Downloading %s" % model["label"])
            with tempfile.TemporaryDirectory(prefix="vibetool-sherpa-model-") as temporary:
                archive = Path(temporary) / "model.tar.bz2"
                _download(model["url"], archive,
                          lambda value: progress(20 + value * 60 // 100, "Downloading %s" % model["label"]))
                progress(82, "Unpacking %s" % model["label"])
                _extract_tar(archive, models)
        if not (directory / "tokens.txt").is_file():
            raise InstallError("the sherpa model archive has an unexpected layout")
        _prune_sherpa(directory)
        progress(92, "Checking %s" % model["label"])
        _verify_sherpa(binary, directory)
        return {"backend": "sherpa", "sherpa_executable": str(binary),
                "sherpa_model_dir": str(directory)}
    raise InstallError("unknown engine")


def installed_models():
    result = []
    models = voice_backends.data_dir() / "models"
    for model in voice_models.all_models():
        directory = models / model["dir"]
        if model["engine"] == "vosk":
            ok = (directory / "am").is_dir() and (directory / "conf").is_dir()
        elif model["engine"] == "gigaam":
            ok = (directory / "manifest.json").is_file() or any(directory.glob("*.yaml"))
            ok = ok and all(any(directory.glob("*_%s.onnx" % part))
                            for part in ("encoder", "decoder", "joint"))
        else:
            ok = (directory / "tokens.txt").is_file() and any(directory.glob("encoder*.onnx"))
        entry = dict(model)
        entry["installed"] = ok
        entry["downloadable"] = bool(model.get("url"))
        entry["path"] = str(directory)
        result.append(entry)
    return result


def status():
    vosk_python = voice_backends.discover_vosk_python()
    sherpa_binary = voice_backends.default_sherpa_binary()
    gigaam_python = voice_backends.discover_gigaam_python("onnx")
    return {
        "vosk_runtime": bool(vosk_python),
        "vosk_python": vosk_python,
        "sherpa_binary": os.access(str(sherpa_binary), os.X_OK),
        "sherpa_binary_path": str(sherpa_binary) if os.access(str(sherpa_binary), os.X_OK) else "",
        "gigaam_python": gigaam_python,
        "gigaam_model": str(voice_backends.default_gigaam_model()),
        "models": installed_models(),
    }


class Installer:
    """One background installation at a time, with progress for the UI."""

    def __init__(self):
        self.lock = threading.Lock()
        self.thread = None
        self.state = {"model": None, "engine": None, "state": "idle", "progress": 0,
                      "message": "", "error": None}

    def snapshot(self):
        with self.lock:
            return dict(self.state)

    def start(self, model_id, publish):
        model = voice_models.get(model_id)
        if model is None:
            raise ValueError("Unknown voice model")
        with self.lock:
            if self.thread and self.thread.is_alive():
                raise ValueError("An installation is already running")
            self.state = {"model": model_id, "engine": model["engine"], "state": "running",
                          "progress": 0, "message": "Starting", "error": None}
        self.thread = threading.Thread(target=self._run, args=(model, publish),
                                       name="voice-install", daemon=True)
        self.thread.start()

    def _run(self, model, publish):
        def progress(value, message):
            with self.lock:
                self.state.update(progress=int(value), message=message)
                current = dict(self.state)
            publish(current)

        try:
            paths = _install(model, progress)
            with self.lock:
                self.state.update(state="ready", progress=100, message="Installed", error=None)
                current = dict(self.state)
            publish(current)
            publish({"installed": {"model": model["id"], **paths}})
        except Exception as exc:
            message = str(exc) if isinstance(exc, InstallError) else "Installation failed"
            with self.lock:
                self.state.update(state="error", error=message)
                current = dict(self.state)
            publish(current)
