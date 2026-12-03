"""Catalogue of offline recognition models the user may download.

The catalogue is data, not policy: the mediator picks the backend from
``voice.backend`` and the model from the configured path. The UI lists these
entries, the installer downloads one entry, and the result is written to the
same backend fields. Nothing here is used at recognition time.
"""

MODELS = [
    {
        "id": "gigaam-v3-rnnt-onnx",
        "engine": "gigaam",
        "language": "ru",
        "label": "GigaAM v3 RNNT (Сбер)",
        "size": "≈308 MB",
        "url": "",
        "dir": "gigaam-v3-rnnt-onnx-int8",
        "recommended": True,
        "license": "MIT",
        "source": "https://github.com/salute-developers/GigaAM",
    },
    {
        "id": "vosk-small-ru",
        "engine": "vosk",
        "language": "ru",
        "label": "Vosk small (ru)",
        "size": "45 MB",
        "url": "https://alphacephei.com/vosk/models/vosk-model-small-ru-0.22.zip",
        "dir": "vosk-model-small-ru-0.22",
        "recommended": True,
    },
    {
        "id": "vosk-large-ru",
        "engine": "vosk",
        "language": "ru",
        "label": "Vosk large (ru)",
        "size": "1.8 GB",
        "url": "https://alphacephei.com/vosk/models/vosk-model-ru-0.42.zip",
        "dir": "vosk-model-ru-0.42",
        "recommended": False,
    },
    {
        "id": "vosk-small-en",
        "engine": "vosk",
        "language": "en",
        "label": "Vosk small (en)",
        "size": "40 MB",
        "url": "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip",
        "dir": "vosk-model-small-en-us-0.15",
        "recommended": False,
    },
    {
        "id": "sherpa-small-ru",
        "engine": "sherpa",
        "language": "ru",
        "label": "Sherpa small (ru)",
        "size": "≈110 MB",
        "url": ("https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
                "sherpa-onnx-small-zipformer-ru-2024-09-18.tar.bz2"),
        "dir": "sherpa-onnx-small-zipformer-ru-2024-09-18",
        "recommended": True,
    },
    {
        "id": "sherpa-ru",
        "engine": "sherpa",
        "language": "ru",
        "label": "Sherpa full (ru)",
        "size": "≈297 MB",
        "url": ("https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
                "sherpa-onnx-zipformer-ru-2024-09-18.tar.bz2"),
        "dir": "sherpa-onnx-zipformer-ru-2024-09-18",
        "recommended": False,
    },
]


def all_models():
    return [dict(item) for item in MODELS]


def get(model_id):
    for item in MODELS:
        if item["id"] == model_id:
            return dict(item)
    return None
