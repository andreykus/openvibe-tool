"""Cancellable subprocess boundary for transcription, including HTTP requests.

The backend choice goes through ``vibetool.voice_backends.select``: the worker is
only a thin process wrapper, the mediator owns the network/offline decision.
"""
import json
import sys
from pathlib import Path

from vibetool import voice_backends


def transcribe(audio, config):
    return voice_backends.select(config).transcribe(audio, config)


def main():
    try:
        config = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        text = transcribe(sys.argv[1], config)
        if text is not None:
            sys.stdout.buffer.write(text.encode("utf-8"))
    except Exception:
        # Parent reports a generic error. No API response bodies or tokens.
        sys.exit(1)


if __name__ == "__main__":
    main()
