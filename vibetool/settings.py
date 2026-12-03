"""Application settings (language) stored apart from the deck configuration."""
import json
import os
import shutil
import tempfile
from pathlib import Path

from . import i18n

VERSION = 1


def settings_path():
    base = os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))
    return Path(base) / "vibetool" / "settings.json"


THEMES = ("dark", "light", "system")
ACCENTS = ("amber", "green", "blue", "violet", "rose")


def defaults():
    return {"version": VERSION, "language": i18n.resolve_language(), "theme": "dark",
            "accent": "amber"}


def validate(value):
    if not isinstance(value, dict):
        raise ValueError("Settings must be a JSON object")
    if set(value) - {"version", "language", "theme", "accent"} or not {"version", "language"} <= set(value):
        raise ValueError("Unknown settings field")
    if type(value["version"]) is not int or value["version"] != VERSION:
        raise ValueError("Unsupported settings version")
    if value["language"] not in i18n.available():
        raise ValueError("Unknown language")
    if value.get("theme", "dark") not in THEMES:
        raise ValueError("Unknown theme")
    if value.get("accent", "amber") not in ACCENTS:
        raise ValueError("Unknown accent")
    result = dict(value)
    result.setdefault("theme", "dark")
    result.setdefault("accent", "amber")
    return result


class SettingsStore:
    """Language setting with the same atomic-write discipline as the config."""

    def __init__(self, path=None):
        self.path = Path(path) if path else settings_path()
        self.error = None
        self.value = defaults()
        if self.path.exists():
            try:
                self.value = validate(json.loads(self.path.read_text(encoding="utf-8")))
            except (ValueError, OSError, TypeError) as exc:
                self.error = str(exc)

    def save(self, value):
        value = validate(value)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, temporary = tempfile.mkstemp(prefix=".settings-", dir=str(self.path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(value, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(temporary, 0o600)
            if self.path.exists():
                shutil.copy2(str(self.path), str(self.path) + ".bak")
                os.chmod(str(self.path) + ".bak", 0o600)
            os.replace(temporary, str(self.path))
            directory = os.open(str(self.path.parent), os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
            self.value, self.error = value, None
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return value

    def set_language(self, language):
        value = self.save({"version": VERSION, "language": language,
                           "theme": self.value.get("theme", "dark"),
                           "accent": self.value.get("accent", "amber")})
        return value["language"]

    def set_theme(self, theme):
        value = self.save({"version": VERSION, "language": self.value["language"],
                           "theme": theme, "accent": self.value.get("accent", "amber")})
        return value["theme"]

    def set_accent(self, accent):
        value = self.save({"version": VERSION, "language": self.value["language"],
                           "theme": self.value.get("theme", "dark"), "accent": accent})
        return value["accent"]
