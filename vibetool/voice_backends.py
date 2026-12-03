"""Transcription backends and the mediator that picks one.

The driver never calls a transcriber directly: ``select(config)`` returns the
backend named by ``voice.backend``, and every backend declares whether it needs
the network. That keeps the offline promise checkable instead of implied.
"""
import functools
import json
import os
import re
import shutil
import subprocess
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

MAX_RESPONSE = 1048576


VOSK_MODEL_NAME = "vosk-model-small-ru-0.22"
SHERPA_MODEL_NAME = "sherpa-onnx-small-zipformer-ru-2024-09-18"
GIGAAM_MODEL_NAME = "gigaam-v3-rnnt-onnx-int8"


def data_dir():
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return Path(base) / "vibetool"


def default_vosk_model():
    return data_dir() / "models" / VOSK_MODEL_NAME


def default_vosk_python():
    return data_dir() / "venvs" / "vosk" / "bin" / "python"


@functools.lru_cache(maxsize=16)
def python_has_vosk(path):
    if not path or not os.access(path, os.X_OK):
        return False
    try:
        result = subprocess.run([path, "-c", "import vosk"], stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def discover_vosk_python():
    candidates = (str(default_vosk_python()),
                  os.path.expanduser("~/.local/share/uv/tools/vosk/bin/python"),
                  shutil.which("python3") or "")
    for candidate in candidates:
        if python_has_vosk(candidate):
            return candidate
    return ""


def default_sherpa_binary():
    return data_dir() / "sherpa" / "bin" / "sherpa-onnx-offline"


def default_sherpa_model():
    return data_dir() / "models" / SHERPA_MODEL_NAME


def default_gigaam_python():
    return data_dir() / "venvs" / "gigaam-onnx" / "bin" / "python"


def default_gigaam_model():
    return data_dir() / "models" / GIGAAM_MODEL_NAME


def gigaam_worker_path():
    root = Path(__file__).resolve().parents[1]
    for candidate in (root / "helpers" / "gigaam-worker",
                      root / "scripts" / "gigaam_worker.py"):
        if candidate.is_file():
            return candidate
    return root / "scripts" / "gigaam_worker.py"


@functools.lru_cache(maxsize=16)
def python_has_modules(path, modules):
    if not path or not os.access(path, os.X_OK):
        return False
    try:
        result = subprocess.run(
            [path, "-c", "import " + ", ".join(modules)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def discover_gigaam_python(mode="onnx"):
    modules = ("gigaam", "torch") if mode == "runtime" else ("numpy", "onnxruntime")
    candidates = (str(default_gigaam_python()), shutil.which("python3") or "")
    for candidate in candidates:
        if python_has_modules(candidate, modules):
            return candidate
    return ""


class Backend:
    id = ""
    network = False
    summary = ""

    def available(self, config):
        """Return (ok, reason) without touching the audio."""
        return True, ""

    def uses_network(self, config):
        """True when this backend talks to a non-loopback host."""
        return self.network

    def transcribe(self, audio, config):
        raise NotImplementedError


class CommandBackend(Backend):
    id = "command"
    network = False
    summary = "External command, output on stdout"

    def available(self, config):
        if not config.get("command"):
            return False, "Configure an executable and {audio} argument first"
        return True, ""

    def transcribe(self, audio, config):
        ok, reason = self.available(config)
        if not ok:
            raise ValueError(reason)
        argv = [arg.replace("{audio}", audio).replace("{language}", config["language"])
                for arg in config["command"]]
        if not any("{audio}" in arg for arg in config["command"]):
            argv.append(audio)
        result = subprocess.run(argv, stdin=subprocess.DEVNULL, timeout=config["timeout_seconds"])
        if result.returncode:
            raise RuntimeError("Transcription command failed")
        return None  # the external command already wrote UTF-8 to stdout


class VoskBackend(Backend):
    id = "vosk"
    network = False
    summary = "Local Vosk model, offline"

    def paths(self, config):
        python = config.get("vosk_python") or discover_vosk_python() or str(default_vosk_python())
        model = Path(config.get("vosk_model") or default_vosk_model())
        script = Path(__file__).with_name("vosk_transcribe.py")
        return python, model, script

    def available(self, config):
        python, model, script = self.paths(config)
        if not os.access(python, os.X_OK):
            return False, "Vosk Python environment is not installed"
        if not (model / "am").is_dir() or not (model / "conf").is_dir():
            return False, "Vosk model is not installed"
        if not script.is_file():
            return False, "Vosk helper script is missing"
        return True, ""

    def transcribe(self, audio, config):
        ok, reason = self.available(config)
        if not ok:
            raise ValueError(reason)
        python, model, script = self.paths(config)
        result = subprocess.run([python, str(script), str(model), audio],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=config["timeout_seconds"],
                                text=True, encoding="utf-8", errors="replace")
        if result.returncode:
            raise RuntimeError("Vosk failed")
        return result.stdout.strip()


class WhisperBackend(Backend):
    id = "whisper"
    network = False
    summary = "Local whisper.cpp, offline"

    def available(self, config):
        if not Path(config.get("model_path", "")).is_file():
            return False, "Whisper model does not exist"
        return True, ""

    def transcribe(self, audio, config):
        ok, reason = self.available(config)
        if not ok:
            raise ValueError(reason)
        model = config["model_path"]
        output = str(Path(audio).with_suffix(".transcript"))
        argv = [config["whisper_executable"], "-m", model, "-f", audio,
                "-l", config["language"], "-otxt", "-of", output, "-nt", "-np"]
        result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=config["timeout_seconds"])
        if result.returncode:
            raise RuntimeError("whisper.cpp failed")
        return Path(output + ".txt").read_text(encoding="utf-8").strip()


class ApiBackend(Backend):
    id = "api"
    network = True
    summary = "OpenAI-compatible speech-to-text endpoint"

    def available(self, config):
        if not os.environ.get(config.get("api_key_env", ""), ""):
            return False, "Transcription API credential is missing"
        return True, ""

    def uses_network(self, config):
        host = urllib.parse.urlsplit(config.get("api_url", "")).hostname
        return host not in ("localhost", "127.0.0.1", "::1")

    def transcribe(self, audio, config):
        ok, reason = self.available(config)
        if not ok:
            raise ValueError(reason)
        url = config["api_url"]
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme != "https" and not (
            parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1", "::1")
        ):
            raise ValueError("Remote transcription requires HTTPS")
        if parsed.username or parsed.password:
            raise ValueError("Credentials must be an environment variable")
        token = os.environ.get(config["api_key_env"], "")
        if not token:
            raise ValueError("Transcription API credential is missing")
        boundary = "vibetool-" + uuid.uuid4().hex
        parts = []
        fields = {"model": config["api_model"], "response_format": "json"}
        if config["language"] != "auto":
            fields["language"] = config["language"]
        for name, value in fields.items():
            parts.append(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n'
                          % (boundary, name, value)).encode("utf-8"))
        parts.append(('--%s\r\nContent-Disposition: form-data; name="file"; filename="audio.wav"\r\n'
                      'Content-Type: audio/wav\r\n\r\n' % boundary).encode("ascii"))
        parts.extend([Path(audio).read_bytes(), ("\r\n--%s--\r\n" % boundary).encode("ascii")])
        request = urllib.request.Request(url, data=b"".join(parts), headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "multipart/form-data; boundary=" + boundary,
        })

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None  # never forward the Authorization header to a redirect
        with urllib.request.build_opener(NoRedirect).open(
                request, timeout=config["timeout_seconds"]) as response:
            body = response.read(MAX_RESPONSE + 1)
        if len(body) > MAX_RESPONSE:
            raise ValueError("Transcription response too large")
        text = json.loads(body.decode("utf-8")).get("text")
        if not isinstance(text, str):
            raise ValueError("Transcription response missing text")
        return text.strip()


class SherpaBackend(Backend):
    id = "sherpa"
    network = False
    summary = "Local sherpa-onnx offline (paraformer, zipformer, Vosk models)"

    def _layout(self, config):
        """Return (ok, reason, argv fragment) for the model directory."""
        directory = Path(config.get("sherpa_model_dir") or default_sherpa_model())
        if not directory.is_dir():
            return False, "Sherpa model directory does not exist", []
        tokens = directory / "tokens.txt"
        if not tokens.is_file():
            return False, "tokens.txt is missing from the sherpa model directory", []
        for candidate in ("model.onnx", "model.int8.onnx"):
            model = directory / candidate
            if model.is_file():
                return True, "", ["--paraformer=" + str(model), "--tokens=" + str(tokens)]
        encoders = sorted(directory.glob("encoder*.onnx"))
        decoders = sorted(directory.glob("decoder*.onnx"))
        joiners = sorted(directory.glob("joiner*.onnx"))
        if encoders and decoders and joiners:
            return True, "", [
                "--tokens=" + str(tokens),
                "--encoder=" + str(encoders[0]),
                "--decoder=" + str(decoders[0]),
                "--joiner=" + str(joiners[0])]
        return False, "Unsupported sherpa model layout", []

    def binary(self, config):
        executable = config.get("sherpa_executable") or str(default_sherpa_binary())
        if "/" in executable:
            return executable if os.access(executable, os.X_OK) else ""
        return shutil.which(executable) or ""

    def available(self, config):
        if not self.binary(config):
            return False, "sherpa-onnx-offline is not installed"
        ok, reason, _ = self._layout(config)
        return ok, reason

    def transcribe(self, audio, config):
        executable = self.binary(config)
        if not executable:
            raise ValueError("sherpa-onnx-offline is not installed")
        ok, reason, fragment = self._layout(config)
        if not ok:
            raise ValueError(reason)
        argv = [executable] + fragment + [audio]
        result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=config["timeout_seconds"],
                                text=True, encoding="utf-8", errors="replace")
        if result.returncode:
            raise RuntimeError("sherpa-onnx failed")
        output = result.stdout.strip()
        for line in reversed(output.splitlines()):
            candidate = line.strip()
            if not candidate.startswith("{"):
                continue
            try:
                payload = json.loads(candidate)
            except ValueError:
                continue
            text = payload.get("text")
            if isinstance(text, str):
                return text.strip()
        lines = []
        for line in output.splitlines():
            text = re.sub(r"^\s*\d+(?:\.\d+)?\s*--\s*\d+(?:\.\d+)?\s*:\s*", "", line).strip()
            if text:
                lines.append(text)
        return " ".join(lines).strip()


class GigaAMBackend(Backend):
    id = "gigaam"
    network = False
    summary = "Local GigaAM, offline (ONNX runner or PyTorch runtime)"

    def paths(self, config):
        mode = config.get("gigaam_mode", "onnx")
        python = (config.get("gigaam_python") or discover_gigaam_python(mode)
                  or str(default_gigaam_python()))
        model = Path(config.get("gigaam_model") or default_gigaam_model())
        return python, model, gigaam_worker_path()

    def _layout(self, config):
        mode = config.get("gigaam_mode", "onnx")
        _, directory, _ = self.paths(config)
        if not directory.is_dir():
            return False, "GigaAM model directory does not exist"
        if mode == "runtime":
            if not any(directory.glob("*.ckpt")):
                return False, "GigaAM checkpoint is not installed"
            return True, ""
        if not any(directory.glob("*_encoder.onnx")):
            return False, "GigaAM ONNX encoder is missing"
        for part in ("decoder", "joint"):
            if not any(directory.glob("*_%s.onnx" % part)):
                return False, "GigaAM ONNX %s is missing" % part
        if not (directory / "manifest.json").is_file() and not any(directory.glob("*.yaml")):
            return False, "GigaAM model manifest is missing"
        return True, ""

    def available(self, config):
        mode = config.get("gigaam_mode", "onnx")
        python, _, script = self.paths(config)
        if not os.access(python, os.X_OK):
            return False, "GigaAM Python environment is not installed"
        if not script.is_file():
            return False, "GigaAM worker script is missing"
        modules = ("gigaam", "torch") if mode == "runtime" else ("numpy", "onnxruntime")
        if not python_has_modules(python, modules):
            required = "gigaam and PyTorch" if mode == "runtime" else "numpy and onnxruntime"
            return False, "GigaAM environment has no %s" % required
        return self._layout(config)

    def transcribe(self, audio, config):
        ok, reason = self.available(config)
        if not ok:
            raise ValueError(reason)
        python, model, script = self.paths(config)
        mode = config.get("gigaam_mode", "onnx")
        device = config.get("gigaam_device", "cpu")
        argv = [python, str(script), "--model", str(model), "--mode", mode,
                "--device", device, "--audio", audio]
        result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=config["timeout_seconds"],
                                text=True, encoding="utf-8", errors="replace")
        if result.returncode == 3 and device == "cuda":
            argv[argv.index("--device") + 1] = "cpu"
            result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL,
                                    timeout=config["timeout_seconds"], text=True,
                                    encoding="utf-8", errors="replace")
        if result.returncode:
            raise RuntimeError("GigaAM failed")
        return result.stdout.strip()


BACKENDS = {backend.id: backend for backend in (
    CommandBackend(), VoskBackend(), WhisperBackend(), SherpaBackend(), GigaAMBackend(),
    ApiBackend())}


def describe():
    """Mediator catalogue for the UI: id, network requirement, availability."""
    return [{"id": backend.id, "network": backend.network, "summary": backend.summary}
            for backend in BACKENDS.values()]


def select(config):
    """Pick the backend named by ``voice.backend``."""
    name = config.get("backend")
    backend = BACKENDS.get(name)
    if backend is None:
        raise ValueError("Unknown backend")
    return backend
