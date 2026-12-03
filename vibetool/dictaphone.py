"""Persistent dictaphone recordings with offline transcription.

The daemon records into a private raw file, finalises a 16 kHz mono WAV in the
per-user data directory, and transcribes it with the selected voice backend in
a separate ``transcribe_worker`` process.  Audio is never deleted implicitly.
"""
import copy
import json
import re
import secrets
import subprocess
import sys
import threading
import time
import wave

from .actions import terminate
from .i18n import t
from .voice import recorder_argv
from . import voice_backends

ID_RE = re.compile(r"^[0-9]{8}-[0-9]{6}-[0-9a-f]{6}$")


def recordings_dir():
    directory = voice_backends.data_dir() / "recordings"
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    return directory


def _write_meta(path, value):
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


class Dictaphone:
    def __init__(self, settings, config, bus):
        self.settings = settings
        self.config = config
        self.bus = bus
        self.lock = threading.RLock()
        self.state = "idle"
        self.error = None
        self.current = None
        self.started_at = None
        self.deadline = None
        self.recorder = None
        self.record_file = None
        self.raw_path = None
        self.worker = None
        self.generation = 0

    def snapshot(self):
        with self.lock:
            elapsed = int(time.monotonic() - self.started_at) if self.started_at else 0
            return {"state": self.state, "id": self.current, "elapsed": elapsed,
                    "error": self.error, "max_seconds": self.settings()["max_seconds"]}

    def _publish(self):
        self.bus.publish("dictaphone", **self.snapshot())

    def _set(self, state, error=None):
        self.state, self.error = state, error
        self._publish()

    def start(self):
        with self.lock:
            if self.state == "recording":
                return
            if self.worker and self.worker.is_alive():
                return
            settings = copy.deepcopy(self.settings())
            voice = copy.deepcopy(self.config()["voice"])
            try:
                argv = recorder_argv(voice)
                now = time.localtime()
                recording_id = time.strftime("%Y%m%d-%H%M%S", now) + "-" + secrets.token_hex(3)
                self.raw_path = recordings_dir() / (recording_id + ".raw")
                self.record_file = self.raw_path.open("wb")
                self.recorder = subprocess.Popen(argv, stdin=subprocess.DEVNULL,
                                                 stdout=self.record_file,
                                                 stderr=subprocess.DEVNULL,
                                                 start_new_session=True)
                self.current = recording_id
                self.started_at = time.monotonic()
                self.deadline = self.started_at + settings["max_seconds"]
                self.generation += 1
                _write_meta(recordings_dir() / (recording_id + ".json"), {
                    "id": recording_id,
                    "name": time.strftime("Запись %d.%m.%Y %H:%M", now),
                    "created_at": time.time(),
                    "duration_ms": 0,
                    "size_bytes": 0,
                    "status": "recording",
                    "transcript": "",
                    "backend": settings.get("backend") or voice.get("backend", ""),
                    "error": "",
                })
                self._set("recording")
            except (OSError, ValueError) as exc:
                self._close_recorder()
                self.current = None
                self.started_at = None
                self._set("error", str(exc) or t("err.dictaphone.recorder"))

    def tick(self):
        with self.lock:
            if self.state != "recording":
                return
            if self.recorder.poll() is not None:
                self._finish(t("err.dictaphone.stream_ended"))
            elif self.deadline and time.monotonic() >= self.deadline:
                self.stop()

    def stop(self):
        with self.lock:
            if self.state != "recording":
                return
            self._finish("")

    def _finish(self, error):
        recording_id = self.current
        self._close_recorder()
        if not recording_id or not self.raw_path:
            self._set("idle")
            return
        raw, wav = self.raw_path, self.raw_path.with_suffix(".wav")
        try:
            with wave.open(str(wav), "wb") as output:
                output.setnchannels(1)
                output.setsampwidth(2)
                output.setframerate(16000)
                with raw.open("rb") as source:
                    while True:
                        chunk = source.read(1024 * 1024)
                        if not chunk:
                            break
                        output.writeframes(chunk[:len(chunk) // 2 * 2])
        finally:
            raw.unlink(missing_ok=True)
        meta_path = recordings_dir() / (recording_id + ".json")
        meta = self._read(meta_path)
        meta.update(status="transcribing", duration_ms=self._duration(wav),
                    size_bytes=wav.stat().st_size, error=error)
        _write_meta(meta_path, meta)
        self.current, self.started_at, self.deadline, self.raw_path = None, None, None, None
        self._set("transcribing", error or None)
        generation = self.generation
        self.worker = threading.Thread(target=self._transcribe,
                                       args=(recording_id, wav, generation),
                                       name="dictaphone-transcription", daemon=True)
        self.worker.start()

    def _transcribe(self, recording_id, wav, generation):
        meta_path = recordings_dir() / (recording_id + ".json")
        meta = self._read(meta_path)
        config = copy.deepcopy(self.config()["voice"])
        backend = self.settings().get("backend")
        if backend:
            config["backend"] = backend
        config_path = recordings_dir() / (recording_id + ".backend.json")
        try:
            config_path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "vibetool.transcribe_worker", str(wav), str(config_path)],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=config.get("timeout_seconds", 180), text=True,
                encoding="utf-8", errors="replace")
            if result.returncode:
                raise RuntimeError(t("err.dictaphone.transcription"))
            meta.update(status="ready", transcript=result.stdout.strip(), error="")
        except Exception as exc:
            meta.update(status="error", error=str(exc) or t("err.dictaphone.transcription"))
        finally:
            config_path.unlink(missing_ok=True)
            _write_meta(meta_path, meta)
            with self.lock:
                if generation == self.generation:
                    self._set("idle")
            self.bus.publish("recordings_changed")

    def _close_recorder(self):
        terminate(self.recorder)
        self.recorder = None
        if self.record_file:
            self.record_file.close()
            self.record_file = None

    @staticmethod
    def _duration(wav):
        try:
            with wave.open(str(wav), "rb") as source:
                return int(source.getnframes() * 1000 / source.getframerate())
        except (OSError, wave.Error):
            return 0

    @staticmethod
    def _read(path):
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            return value if isinstance(value, dict) else {}
        except (OSError, ValueError):
            return {}

    def list(self):
        return self.recordings()

    def recordings(self):
        items = []
        for path in recordings_dir().glob("*.json"):
            if path.name.endswith(".backend.json"):
                continue
            item = self._read(path)
            if not item.get("id"):
                continue
            item["audio"] = "/api/recordings/%s/audio" % item["id"]
            item["text"] = "/api/recordings/%s/text" % item["id"]
            items.append(item)
        items.sort(key=lambda item: item.get("created_at", 0), reverse=True)
        return items

    def get(self, recording_id):
        if not ID_RE.match(str(recording_id)):
            raise ValueError("Invalid recording")
        meta = self._read(recordings_dir() / (str(recording_id) + ".json"))
        if not meta:
            raise ValueError("Unknown recording")
        return meta

    def rename(self, recording_id, name):
        meta = self.get(recording_id)
        name = str(name).strip()
        if not name or len(name) > 120:
            raise ValueError("Invalid recording name")
        meta["name"] = name
        _write_meta(recordings_dir() / (str(recording_id) + ".json"), meta)
        self.bus.publish("recordings_changed")
        return meta

    def delete(self, recording_id):
        meta = self.get(recording_id)
        with self.lock:
            if recording_id == self.current:
                self.stop()
        for suffix in (".wav", ".json", ".raw", ".backend.json"):
            (recordings_dir() / (str(recording_id) + suffix)).unlink(missing_ok=True)
        self.bus.publish("recordings_changed")
        return meta

    def retry(self, recording_id):
        meta = self.get(recording_id)
        wav = recordings_dir() / (str(recording_id) + ".wav")
        if not wav.is_file():
            raise ValueError("Recording audio is missing")
        meta.update(status="transcribing", error="")
        _write_meta(recordings_dir() / (str(recording_id) + ".json"), meta)
        with self.lock:
            generation = self.generation
            self._set("transcribing")
            self.worker = threading.Thread(target=self._transcribe,
                                           args=(str(recording_id), wav, generation),
                                           name="dictaphone-transcription", daemon=True)
            self.worker.start()
        return meta

    def close(self):
        with self.lock:
            if self.state == "recording":
                self._finish(t("err.dictaphone.service_stopped"))
            self.generation += 1
