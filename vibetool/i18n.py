"""Message catalogs and language resolution (standard library only).

One JSON file per locale in ``locales/``. The same files are served to the browser,
so interface text and daemon messages share a single source of truth.
"""
import json
import logging
import os
import re
from pathlib import Path

LOGGER = logging.getLogger("vibetool.i18n")

DEFAULT_LANGUAGE = "ru"
FALLBACK_LANGUAGE = "en"
KEY_RE = re.compile(r"^(ui|msg|err|preset|doc)\.[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$")
PLACEHOLDER_RE = re.compile(r"\{([a-z][a-z0-9_]*)\}")
MAX_VALUE = 2000
PLURAL_SUFFIXES = ("_one", "_few", "_many", "_other")

_cache = {}
_language = None


def catalog_dir():
    """Locate ``locales/`` for both the checkout and the installed package."""
    candidates = (
        Path(__file__).resolve().parent.parent / "locales",
        Path(__file__).resolve().parent / "locales",
    )
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return candidates[0]


def _load(language):
    if language in _cache:
        return _cache[language]
    path = catalog_dir() / ("%s.json" % language)
    if not path.is_file():
        raise ValueError("Missing locale catalog: %s" % language)
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Locale catalog must be a JSON object: %s" % path.name)
    catalog = {}
    for key, value in raw.items():
        if not KEY_RE.match(key):
            raise ValueError("Invalid message key in %s: %s" % (path.name, key))
        if not isinstance(value, str) or not value or len(value) > MAX_VALUE:
            raise ValueError("Invalid message value for %s in %s" % (key, path.name))
        if value != value.strip() or "\x00" in value:
            raise ValueError("Message value must be trimmed without NUL: %s" % key)
        if key in catalog:
            raise ValueError("Duplicate message key in %s: %s" % (path.name, key))
        catalog[key] = value
    _cache[language] = catalog
    return catalog


def available():
    """Languages discovered from the catalog files, sorted."""
    directory = catalog_dir()
    if not directory.is_dir():
        return []
    return sorted(path.stem for path in directory.glob("*.json")
                  if path.stem not in ("sources", "patterns"))


def resolve_language(environ=None, available_languages=None):
    """System locale → available language, otherwise the project language."""
    environ = os.environ if environ is None else environ
    languages = available() if available_languages is None else available_languages
    for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = environ.get(name, "") or ""
        primary = value.split(".")[0].split("_")[0].strip().lower()
        if primary in languages:
            return primary
    return DEFAULT_LANGUAGE if DEFAULT_LANGUAGE in languages else (
        languages[0] if languages else DEFAULT_LANGUAGE)


def current():
    global _language
    if _language is None:
        _language = resolve_language()
    return _language


def set_language(language):
    """Switch the active language; raises for languages without a catalog."""
    global _language
    if language not in available():
        raise ValueError("Unknown language: %s" % language)
    _load(language)
    _language = language
    return _language


def _render(text, params):
    def replace(match):
        name = match.group(1)
        if name in params:
            return str(params[name])
        LOGGER.warning("missing placeholder %s for %r", name, text)
        return match.group(0)

    return PLACEHOLDER_RE.sub(replace, text)


def t(key, **params):
    """Render ``key`` in the active language with the ru → en → key fallback."""
    for language in (current(), FALLBACK_LANGUAGE):
        try:
            catalog = _load(language)
        except ValueError:
            continue
        value = catalog.get(key)
        if value is not None:
            return _render(value, params)
    LOGGER.warning("missing message key: %s", key)
    return key


def plural_ru(count):
    """Russian plural category for ``count``."""
    if count % 10 == 1 and count % 100 != 11:
        return "_one"
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return "_few"
    return "_many"


def plural(key, count):
    """Render a counted message using the current language's plural rules."""
    if count is None:
        return t(key)
    if current() == "ru":
        variant = key + plural_ru(count)
        catalog = _load("ru") if "ru" in available() else {}
        if variant in catalog:
            return t(variant, count=count)
    for suffix in PLURAL_SUFFIXES:
        if key + suffix in _load_catalogs():
            return t(key + suffix, count=count)
    return t(key, count=count)


def _load_catalogs():
    keys = set()
    for language in available():
        try:
            keys.update(_load(language))
        except ValueError:
            continue
    return keys


def reset():
    """Drop cached catalogs (used by tests)."""
    global _language
    _cache.clear()
    _language = None
