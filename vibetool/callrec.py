"""Background call recording: microphone and system output in one file.

Two PulseAudio-compatible streams (the chosen microphone and ``<sink>.monitor``)
are mixed in the daemon into one 16 kHz mono WAV.  Capture is non-exclusive: the
call application keeps its own streams, and nothing changes the default devices
or their volume.  Files are finalised the same way as the dictaphone: raw while
recording, WAV + JSON afterwards.
"""
import array
import copy
import json
import math
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import wave

from .actions import terminate
from . import audio_devices
from . import voice_backends
from .i18n import t

ID_RE = re.compile(r"^[0-9]{8}-[0-9]{6}-[0-9a-f]{6}$")
BLOCK_MS = 20
ONE_SIDED_AFTER = 0.3
PAIR_GRACE = 2.0
MIN_FREE_BYTES = 50 * 1024 * 1024


def calls_dir():
    directory = voice_backends.data_dir() / "calls"
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    return directory


def _write_meta(path, value):
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def mix_s16(left, right):
    """Sum two s16le byte strings with saturation, keeping the shorter length."""
    size = min(len(left), len(right))
    size -= size % 2
    if size <= 0:
        return b""
    samples = array.array("h")
    samples.frombytes(left[:size])
    other = array.array("h")
    other.frombytes(right[:size])
    for index in range(len(samples)):
        value = samples[index] + other[index]
        samples[index] = 32767 if value > 32767 else (-32768 if value < -32768 else value)
    return samples.tobytes()


def _padded(chunk, size):
    return chunk[:size] + b"\0" * (size - len(chunk))


CUE_NOTES = {"start": 880.0, "stop": 660.0}


def _cue_file(kind):
    """Create or reuse a short cue WAV, so start/stop is audible without assets."""
    note = CUE_NOTES.get(kind)
    if note is None:
        return None
    try:
        directory = voice_backends.data_dir() / "cues"
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = directory / ("call-%s.wav" % kind)
        if not path.exists():
            rate = audio_devices.RATE
            frames = int(rate * 0.14)
            samples = array.array("h")
            for index in range(frames):
                fade = min(1.0, index / (rate * 0.005), (frames - index) / (rate * 0.005))
                samples.append(int(7000 * fade * math.sin(2 * math.pi * note * index / rate)))
            with wave.open(str(path), "wb") as output:
                output.setnchannels(1)
                output.setsampwidth(2)
                output.setframerate(rate)
                output.writeframes(samples.tobytes())
        return path
    except (OSError, wave.Error):
        return None


def cue(kind):
    """Play a start/stop cue in the background; never block or raise."""
    player = shutil.which("paplay") or shutil.which("pw-play")
    path = _cue_file(kind)
    if not player or not path:
        return
    try:
        process = subprocess.Popen([player, str(path)], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   start_new_session=True)
    except OSError:
        return
    threading.Thread(target=_reap, args=(process,), name="callrec-cue", daemon=True).start()


def _reap(process):
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        try:
            process.kill()
        except OSError:
            pass


class CallRecorder:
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
        self.recorders = []
        self.record_file = None
        self.raw_path = None
        self.mixer = None
        self.generation = 0
        self._stop = threading.Event()
        self._buffers = {}
        self._eof = {}
        self._last_data = {}
        self._paired = False
        self._started = 0.0
        self._session = None
        self._levels = {"mic": None, "system": None}
        self._write_failed = False
        self._buffer_lock = threading.Lock()

    def snapshot(self):
        with self.lock:
            elapsed = int(time.monotonic() - self.started_at) if self.started_at else 0
            return {"state": self.state, "id": self.current, "elapsed": elapsed,
                    "error": self.error, "max_seconds": self.settings()["max_seconds"]}

    def _publish(self):
        self.bus.publish("call", **self.snapshot())

    def _set(self, state, error=None):
        self.state, self.error = state, error
        self._publish()

    # -- recording ---------------------------------------------------------

    def start(self):
        with self.lock:
            if self.state == "recording":
                raise ValueError(t("msg.callrec.busy"))
            if not audio_devices.available():
                raise ValueError(t("msg.callrec.unavailable"))
            settings = copy.deepcopy(self.settings())
            voice = copy.deepcopy(self.config()["voice"])
            devices = audio_devices.resolve(settings)
            self._session = settings
            now = time.localtime()
            recording_id = time.strftime("%Y%m%d-%H%M%S", now) + "-" + secrets.token_hex(3)
            raw_path = calls_dir() / (recording_id + ".raw")
            self.raw_path = raw_path
            self.record_file = raw_path.open("wb")
            self._started = time.monotonic()
            self._buffers = {"mic": bytearray(), "system": bytearray()}
            self._eof = {"mic": False, "system": False}
            self._last_data = {"mic": self._started, "system": self._started}
            self._paired = False
            self._write_failed = False
            self._levels = {"mic": None, "system": None}
            self._stop.clear()
            try:
                for name, device in (("mic", devices["mic"]["name"]),
                                     ("system", devices["system"]["monitor"])):
                    argv = audio_devices.recorder_argv(device)
                    process = subprocess.Popen(argv, stdin=subprocess.DEVNULL,
                                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                               start_new_session=True)
                    self.recorders.append((name, process))
                    threading.Thread(target=self._read_stream, args=(name, process.stdout),
                                     name="callrec-" + name, daemon=True).start()
            except (OSError, ValueError) as exc:
                self._close_recorders()
                if self.record_file:
                    self.record_file.close()
                    self.record_file = None
                raw_path.unlink(missing_ok=True)
                self.raw_path = None
                self._set("error", str(exc) or t("msg.callrec.unavailable"))
                raise ValueError(str(exc) or t("msg.callrec.unavailable"))
            self.current = recording_id
            self.started_at = time.monotonic()
            self.deadline = self.started_at + settings["max_seconds"]
            self.generation += 1
            _write_meta(calls_dir() / (recording_id + ".json"), {
                "id": recording_id,
                "name": time.strftime("Созвон %d.%m.%Y %H:%M", now),
                "created_at": time.time(),
                "duration_ms": 0,
                "size_bytes": 0,
                "status": "recording",
                "transcript": "",
                "backend": settings.get("backend") or voice.get("backend", ""),
                "error": "",
                "sources": devices,
            })
            self.mixer = threading.Thread(target=self._mix_loop, name="callrec-mixer", daemon=True)
            self.mixer.start()
            self._set("recording")
            if settings.get("beep"):
                cue("start")

    def _read_stream(self, name, stream):
        try:
            while True:
                chunk = stream.read1(4096) if hasattr(stream, "read1") else stream.read(4096)
                if not chunk:
                    break
                with self._buffer_lock:
                    self._buffers[name] += chunk
                    self._last_data[name] = time.monotonic()
        except (OSError, ValueError):
            pass
        finally:
            self._eof[name] = True

    def _observe(self, name, chunk):
        level = audio_devices.level_dbfs(chunk)
        if level is None:
            return
        current = self._levels.get(name)
        if current is None or level > current:
            self._levels[name] = level

    def _take_blocks(self, block, pad):
        """Take at most one realtime block from each side, optionally padding silence."""
        with self._buffer_lock:
            mic = self._buffers["mic"]
            system = self._buffers["system"]
            na = len(mic) - len(mic) % 2
            nb = len(system) - len(system) % 2
            if pad:
                if not na and not nb:
                    return None
                take = min(max(na, nb), block)
                take -= take % 2
                left = bytes(mic[:take])
                del mic[:take]
                right = bytes(system[:take])
                del system[:take]
                if na and nb:
                    self._paired = True
                self._observe("mic", left)
                self._observe("system", right)
                return mix_s16(_padded(left, take), _padded(right, take))
            if na < block or nb < block:
                return None
            left = bytes(mic[:block])
            del mic[:block]
            right = bytes(system[:block])
            del system[:block]
            self._paired = True
            self._observe("mic", left)
            self._observe("system", right)
            return mix_s16(left, right)

    def _mix_loop(self):
        block = audio_devices.RATE * BLOCK_MS // 1000 * 2
        tick = BLOCK_MS / 1000.0
        while True:
            stopping = self._stop.is_set()
            now = time.monotonic()
            with self._buffer_lock:
                ready = (len(self._buffers["mic"]) >= block and
                         len(self._buffers["system"]) >= block)
            if ready:
                payload = self._take_blocks(block, False)
            elif stopping:
                payload = self._take_blocks(block, True)
                if payload is None:
                    break
            else:
                with self._buffer_lock:
                    mic_waiting = len(self._buffers["mic"]) > 0
                    system_waiting = len(self._buffers["system"]) > 0
                name = "mic" if mic_waiting else "system"
                other = "system" if name == "mic" else "mic"
                silent_for = now - self._last_data[other]
                allowed = (self._paired and silent_for > ONE_SIDED_AFTER) or (
                    not self._paired and now - self._started > PAIR_GRACE)
                payload = self._take_blocks(block, True) if allowed and (mic_waiting or system_waiting) else None
            if payload and self.record_file:
                try:
                    self.record_file.write(payload)
                except OSError:
                    self._write_failed = True
                    self._stop.set()
                    break
            if not stopping:
                self._stop.wait(tick)

    def tick(self):
        with self.lock:
            if self.state != "recording":
                return
            if self._write_failed:
                self._finish(t("msg.callrec.failed"))
                return
            if self.deadline and time.monotonic() >= self.deadline:
                self._finish(t("msg.callrec.limit"))
                return
            if self.recorders and all(process.poll() is not None for _, process in self.recorders):
                self._finish(t("msg.callrec.stream"))
                return
            try:
                free = shutil.disk_usage(str(calls_dir())).free
            except OSError:
                free = None
            if free is not None and free < MIN_FREE_BYTES:
                self._finish(t("msg.callrec.disk"))

    def stop(self):
        with self.lock:
            if self.state != "recording":
                return
            self._finish("")

    def _finish(self, error):
        recording_id = self.current
        if not recording_id:
            self._set("idle")
            return
        self.state = "finalizing"
        session = self._session or copy.deepcopy(self.settings())
        if session.get("beep"):
            cue("stop")
        self._stop.set()
        # Stop the producers first: otherwise the mixer keeps draining live audio
        # while it joins and the file grows past the moment the user pressed stop.
        self._close_recorders()
        if self.mixer and self.mixer.is_alive():
            self.mixer.join(timeout=5)
        raw, wav = self.raw_path, self.raw_path.with_suffix(".wav")
        if self.record_file:
            self.record_file.close()
            self.record_file = None
        try:
            self._finalize(raw, wav)
        except (OSError, wave.Error) as exc:
            error = error or str(exc)
        meta_path = calls_dir() / (recording_id + ".json")
        meta = self._read(meta_path)
        settings = session
        transcribe = bool(settings.get("auto_transcribe")) and not error
        meta.update(status="error" if error else ("transcribing" if transcribe else "ready"),
                    duration_ms=self._duration(wav) if wav.exists() else 0,
                    size_bytes=wav.stat().st_size if wav.exists() else 0,
                    levels=dict(self._levels), error=error)
        _write_meta(meta_path, meta)
        self.current, self.started_at, self.deadline = None, None, None
        self.raw_path = None
        self._session = None
        self._set("error" if error else "idle", error or None)
        if transcribe and wav.exists():
            threading.Thread(target=self._transcribe, args=(recording_id, wav),
                             name="callrec-transcription", daemon=True).start()
        self.bus.publish("calls_changed")

    def _finalize(self, raw, wav):
        if not raw or not raw.exists():
            raise OSError(t("msg.callrec.missing"))
        with wave.open(str(wav), "wb") as output:
            output.setnchannels(audio_devices.CHANNELS)
            output.setsampwidth(2)
            output.setframerate(audio_devices.RATE)
            with raw.open("rb") as source:
                while True:
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    output.writeframes(chunk[:len(chunk) // 2 * 2])
        raw.unlink(missing_ok=True)

    def _close_recorders(self):
        for _, process in self.recorders:
            terminate(process)
            if process.stdout:
                process.stdout.close()
        self.recorders = []

    @staticmethod
    def _duration(wav):
        try:
            with wave.open(str(wav), "rb") as source:
                return int(source.getnframes() * 1000 / source.getframerate())
        except (OSError, wave.Error):
            return 0

    def _transcribe(self, recording_id, wav):
        meta_path = calls_dir() / (str(recording_id) + ".json")
        meta = self._read(meta_path)
        config = copy.deepcopy(self.config()["voice"])
        backend = self.settings().get("backend")
        if backend:
            config["backend"] = backend
        config_path = calls_dir() / (str(recording_id) + ".backend.json")
        try:
            config_path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "vibetool.transcribe_worker", str(wav), str(config_path)],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=config.get("timeout_seconds", 180), text=True,
                encoding="utf-8", errors="replace")
            if result.returncode:
                raise RuntimeError(t("err.callrec.transcription"))
            meta.update(status="ready", transcript=result.stdout.strip(), error="")
        except Exception as exc:
            meta.update(status="error", error=str(exc) or t("err.callrec.transcription"))
        finally:
            config_path.unlink(missing_ok=True)
            _write_meta(meta_path, meta)
            self.bus.publish("calls_changed")

    def retry(self, recording_id):
        meta = self.get(recording_id)
        wav = calls_dir() / (str(recording_id) + ".wav")
        if not wav.is_file():
            raise ValueError(t("msg.callrec.missing"))
        meta.update(status="transcribing", error="")
        _write_meta(calls_dir() / (str(recording_id) + ".json"), meta)
        threading.Thread(target=self._transcribe, args=(str(recording_id), wav),
                         name="callrec-transcription", daemon=True).start()
        self.bus.publish("calls_changed")
        return meta

    # -- storage -----------------------------------------------------------

    @staticmethod
    def _read(path):
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            return value if isinstance(value, dict) else {}
        except (OSError, ValueError):
            return {}

    def get(self, recording_id):
        if not ID_RE.match(str(recording_id)):
            raise ValueError("Invalid recording")
        meta = self._read(calls_dir() / (str(recording_id) + ".json"))
        if not meta:
            raise ValueError("Unknown recording")
        return meta

    def calls(self):
        items = []
        for path in calls_dir().glob("*.json"):
            item = self._read(path)
            if not item.get("id"):
                continue
            item["audio"] = "/api/calls/%s/audio" % item["id"]
            item["text"] = "/api/calls/%s/text" % item["id"]
            items.append(item)
        items.sort(key=lambda item: item.get("created_at", 0), reverse=True)
        return items

    def rename(self, recording_id, name):
        meta = self.get(recording_id)
        name = str(name).strip()
        if not name or len(name) > 100:
            raise ValueError("Invalid recording name")
        meta["name"] = name
        _write_meta(calls_dir() / (str(recording_id) + ".json"), meta)
        self.bus.publish("calls_changed")
        return meta

    def delete(self, recording_id):
        meta = self.get(recording_id)
        with self.lock:
            if recording_id == self.current:
                self._finish("")
        for suffix in (".wav", ".json", ".raw", ".json.tmp"):
            (calls_dir() / (str(recording_id) + suffix)).unlink(missing_ok=True)
        self.bus.publish("calls_changed")
        return meta

    def text(self, recording_id):
        return self.get(recording_id).get("transcript") or ""

    # -- recovery ----------------------------------------------------------

    def recover(self):
        directory = voice_backends.data_dir() / "calls"
        if not directory.is_dir():
            return
        for path in directory.glob("*.json"):
            meta = self._read(path)
            if meta.get("status") != "recording":
                continue
            raw = path.with_suffix(".raw")
            wav = path.with_suffix(".wav")
            try:
                if raw.exists() and raw.stat().st_size >= 2:
                    self._finalize(raw, wav)
                    meta.update(status="recovered", duration_ms=self._duration(wav),
                                size_bytes=wav.stat().st_size, error="")
                else:
                    meta.update(status="error", error="Recording interrupted",
                                duration_ms=0, size_bytes=0)
            except (OSError, wave.Error) as exc:
                meta.update(status="error", error=str(exc) or "Recording interrupted")
            _write_meta(path, meta)

    def close(self):
        with self.lock:
            if self.state == "recording":
                self._finish(t("msg.callrec.stopped"))
            self.generation += 1
