#!/usr/bin/env python3
"""Run GigaAM recognition inside its own environment.

The daemon only builds argv and reads stdout, so this file is the only place
that imports NumPy, ONNX Runtime or PyTorch. ``onnx`` mode is self-contained:
it reads the exported encoder/decoder/joint graphs and reproduces the
log-mel frontend and greedy RNNT decoding in NumPy. ``runtime`` mode uses the
upstream ``gigaam`` package for reference-quality inference and is only
installed when the user asks for it.

Contract: ``specs/009-gigaam-offline-asr/contracts/gigaam-worker.md``.
"""
import argparse
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

SAMPLE_RATE = 16000
MAX_SYMBOLS = 10


def fail(message, code=2):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def _scalar(value):
    if value is None:
        return None
    value = value.strip()
    if value in ("null", "~", ""):
        return None
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1].replace("''", "'")
    if value.startswith('"') and value.endswith('"'):
        try:
            return json.loads(value)
        except ValueError:
            return value[1:-1]
    return value


def _number(value, default=None):
    scalar = _scalar(value)
    if scalar is None:
        return default
    try:
        number = float(scalar)
    except (TypeError, ValueError):
        return default
    return int(number) if number.is_integer() else number


def manifest_from_yaml(model_dir):
    """Read the small, pinned export config without requiring PyYAML."""
    configs = sorted(model_dir.glob("*.yaml"))
    if not configs:
        fail("the model directory has neither manifest.json nor a YAML config")
    text = configs[0].read_text(encoding="utf-8")
    lines = text.splitlines()
    vocabulary = []
    in_vocabulary = False
    preprocessor = {}
    decoder = {}
    model_name = ""
    num_classes = None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("model_name:"):
            model_name = _scalar(stripped.split(":", 1)[1]) or ""
        if stripped.startswith("vocabulary:"):
            in_vocabulary = True
            continue
        if in_vocabulary:
            if stripped.startswith("- "):
                vocabulary.append(_scalar(stripped[2:]))
                continue
            if stripped and not line.startswith(" "):
                in_vocabulary = False
        key, separator, value = stripped.partition(":")
        if not separator:
            continue
        if key in ("features", "win_length", "hop_length", "n_fft", "sample_rate",
                   "center", "lowfreq", "highfreq", "mel_scale", "mel_norm"):
            preprocessor[key] = _scalar(value)
        elif key in ("pred_hidden", "pred_rnn_layers"):
            decoder[key] = _number(value)
        elif key == "num_classes":
            num_classes = _number(value)
    if not vocabulary:
        fail("the model config has no vocabulary")
    sample_rate = int(preprocessor.get("sample_rate") or SAMPLE_RATE)
    features = int(preprocessor.get("features") or 64)
    win_length = int(preprocessor.get("win_length") or sample_rate // 50)
    hop_length = int(preprocessor.get("hop_length") or sample_rate // 100)
    n_fft = int(preprocessor.get("n_fft") or win_length)
    center = str(preprocessor.get("center", "false")).lower() == "true"
    highfreq = preprocessor.get("highfreq")
    return {
        "format": 1,
        "model": model_name or configs[0].stem,
        "sample_rate": sample_rate,
        "preprocessor": {
            "features": features,
            "win_length": win_length,
            "hop_length": hop_length,
            "n_fft": n_fft,
            "center": center,
            "f_min": _number(preprocessor.get("lowfreq"), 0),
            "f_max": _number(highfreq, sample_rate / 2),
            "mel_scale": preprocessor.get("mel_scale") or "htk",
            "mel_norm": preprocessor.get("mel_norm"),
        },
        "decoder": {
            "layers": int(decoder.get("pred_rnn_layers") or 1),
            "hidden": int(decoder.get("pred_hidden") or 320),
        },
        "vocabulary": vocabulary,
        "blank_id": (num_classes - 1) if num_classes else len(vocabulary),
    }


def load_manifest(model_dir):
    path = model_dir / "manifest.json"
    if path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not data.get("vocabulary"):
            fail("manifest.json has no vocabulary")
        return data
    return manifest_from_yaml(model_dir)


def read_audio(path, sample_rate):
    """Read the daemon's 16 kHz PCM WAV without external tools when possible."""
    try:
        with wave.open(str(path), "rb") as source:
            if (source.getnchannels() == 1 and source.getsampwidth() == 2
                    and source.getframerate() == sample_rate):
                frames = source.readframes(source.getnframes())
                import numpy as np

                return np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    except (OSError, EOFError, wave.Error):
        pass
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        fail("ffmpeg is required for non-16 kHz audio")
    argv = [ffmpeg, "-nostdin", "-threads", "0", "-i", str(path),
            "-f", "f32le", "-ac", "1", "-acodec", "pcm_f32le",
            "-ar", str(sample_rate), "-"]
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL)
    if result.returncode:
        fail("ffmpeg could not read the audio")
    import numpy as np

    return np.frombuffer(result.stdout, dtype="<f4").copy()


def hz_to_mel(value):
    import math

    return 2595.0 * math.log10(1.0 + value / 700.0)


def mel_to_hz(value):
    return 700.0 * ((10.0 ** (value / 2595.0)) - 1.0)


def mel_filterbank(features, n_fft, sample_rate, f_min, f_max, mel_scale, mel_norm):
    import numpy as np

    if mel_scale not in (None, "", "htk"):
        fail("only the HTK mel scale is supported")
    if mel_norm not in (None, "", "none"):
        fail("only unnormalised mel filters are supported")
    n_freqs = n_fft // 2 + 1
    freqs = np.linspace(0, sample_rate / 2, n_freqs)
    low, high = hz_to_mel(f_min), hz_to_mel(f_max)
    points = mel_to_hz(np.linspace(low, high, features + 2))
    differences = points[1:] - points[:-1]
    slopes = points[None, :] - freqs[:, None]
    down = -slopes[:, :-2] / differences[:-1]
    up = slopes[:, 2:] / differences[1:]
    return np.maximum(0.0, np.minimum(down, up))


def features(audio, config):
    import numpy as np

    pre = config["preprocessor"]
    win, hop, n_fft = int(pre["win_length"]), int(pre["hop_length"]), int(pre["n_fft"])
    if audio.size < win:
        audio = np.pad(audio, (0, win - audio.size))
    if pre.get("center"):
        audio = np.pad(audio, n_fft // 2, mode="reflect")
    window = np.hanning(win + 1)[:-1].astype(np.float64)
    frames = np.lib.stride_tricks.sliding_window_view(audio, win)[::hop]
    spectrum = np.fft.rfft(frames * window, n=n_fft)[:, : n_fft // 2 + 1]
    power = (spectrum.real ** 2 + spectrum.imag ** 2).T
    filters = mel_filterbank(int(pre["features"]), n_fft, int(config["sample_rate"]),
                             float(pre.get("f_min") or 0),
                             float(pre.get("f_max") or config["sample_rate"] / 2),
                             pre.get("mel_scale"), pre.get("mel_norm"))
    mel = filters.T @ power
    return np.log(np.clip(mel, 1e-9, 1e9)).astype(np.float32)[None, :, :]


def transcribe_onnx(model_dir, device, audio_path, config):
    try:
        import numpy as np
        import onnxruntime as runtime
    except ImportError:
        fail("onnxruntime and numpy are not installed in this environment")

    if device == "cuda" and "CUDAExecutionProvider" not in runtime.get_available_providers():
        return 3
    providers = (["CUDAExecutionProvider", "CPUExecutionProvider"]
                 if device == "cuda" else ["CPUExecutionProvider"])
    options = runtime.SessionOptions()
    options.intra_op_num_threads = 8
    options.inter_op_num_threads = 1
    options.log_severity_level = 3

    def session(name):
        path = model_dir / name
        if not path.is_file():
            fail("the model is missing %s" % path.name)
        return runtime.InferenceSession(str(path), providers=providers, sess_options=options)

    parts = config.get("files") or {}
    encoder = session(parts.get("encoder") or "%s_encoder.onnx" % config["model"])
    decoder = session(parts.get("decoder") or "%s_decoder.onnx" % config["model"])
    joint = session(parts.get("joint") or "%s_joint.onnx" % config["model"])

    audio = read_audio(audio_path, int(config["sample_rate"]))
    signal = features(audio, config)
    encoder_inputs = encoder.get_inputs()
    encoded, encoded_length = encoder.run(None, {
        encoder_inputs[0].name: signal,
        encoder_inputs[1].name: np.array([signal.shape[2]], dtype=np.int64),
    })

    decoder_inputs = decoder.get_inputs()
    hidden = np.zeros((config["decoder"]["layers"], 1, config["decoder"]["hidden"]),
                      dtype=np.float32)
    cell = np.zeros_like(hidden)
    blank = int(config["blank_id"])
    prediction, hidden, cell = decoder.run(None, {
        decoder_inputs[0].name: np.array([[blank]], dtype=np.int64),
        decoder_inputs[1].name: hidden,
        decoder_inputs[2].name: cell,
    })
    joint_inputs = joint.get_inputs()
    vocabulary = config["vocabulary"]
    tokens = []
    for frame in range(int(encoded_length[0])):
        signal_frame = encoded[:, :, frame:frame + 1]
        for _ in range(MAX_SYMBOLS):
            logits = joint.run(None, {
                joint_inputs[0].name: signal_frame,
                joint_inputs[1].name: prediction.transpose(0, 2, 1),
            })[0]
            token = int(logits.argmax())
            if token == blank:
                break
            tokens.append(token)
            if token >= len(vocabulary):
                fail("the model emitted a token outside its vocabulary")
            prediction, hidden, cell = decoder.run(None, {
                decoder_inputs[0].name: np.array([[token]], dtype=np.int64),
                decoder_inputs[1].name: hidden,
                decoder_inputs[2].name: cell,
            })
    print("".join(vocabulary[token] for token in tokens))
    return 0


def transcribe_runtime(model_dir, device, audio_path):
    try:
        import gigaam
        import torch
    except ImportError:
        fail("the gigaam package and PyTorch are not installed in this environment")
    if device == "cuda" and not torch.cuda.is_available():
        return 3
    checkpoint = model_dir if model_dir.is_file() else None
    if checkpoint is None:
        candidates = sorted(model_dir.glob("*.ckpt"))
        if not candidates:
            fail("the model directory has no .ckpt checkpoint")
        checkpoint = candidates[0]
    model = gigaam.load_model(str(checkpoint), device=device,
                              download_root=str(checkpoint.parent))
    print(model.transcribe(audio_path).text)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="model directory or .ckpt")
    parser.add_argument("--mode", choices=("onnx", "runtime"), default="onnx")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--audio", required=True)
    args = parser.parse_args(argv)

    model_path = Path(args.model).expanduser()
    audio_path = Path(args.audio).expanduser()
    if not audio_path.is_file():
        fail("the audio file does not exist")
    if args.mode == "runtime":
        if not model_path.exists():
            fail("the model path does not exist")
        return transcribe_runtime(model_path, args.device, str(audio_path))
    if not model_path.is_dir():
        fail("the ONNX model directory does not exist")
    return transcribe_onnx(model_path, args.device, str(audio_path), load_manifest(model_path))


if __name__ == "__main__":
    raise SystemExit(main())
