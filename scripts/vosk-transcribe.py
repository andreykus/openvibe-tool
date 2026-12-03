"""Minimal WAV -> text helper for Vosk (no ffmpeg required)."""
import json
import sys
import wave

from vosk import KaldiRecognizer, Model, SetLogLevel

SetLogLevel(-1)


def main():
    model = Model(sys.argv[1])
    with wave.open(sys.argv[2], "rb") as wav:
        recognizer = KaldiRecognizer(model, wav.getframerate())
        while True:
            data = wav.readframes(4000)
            if not data:
                break
            recognizer.AcceptWaveform(data)
        text = json.loads(recognizer.FinalResult()).get("text", "")
    print(text)


if __name__ == "__main__":
    main()
