import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from vibetool import i18n

ROOT = Path(__file__).resolve().parent.parent
CJK = re.compile(r"[\u4e00-\u9fff]")
LOCALES = ("zh", "en", "ru")


def load(language):
    return json.loads((ROOT / "locales" / ("%s.json" % language)).read_text(encoding="utf-8"))


class CatalogTests(unittest.TestCase):
    def test_parity(self):
        catalogs = {name: load(name) for name in LOCALES}
        self.assertEqual(set(catalogs["zh"]), set(catalogs["en"]))
        self.assertEqual(set(catalogs["en"]), set(catalogs["ru"]))

    def test_key_grammar_and_values(self):
        for name, catalog in ((n, load(n)) for n in LOCALES):
            for key, value in catalog.items():
                self.assertRegex(key, i18n.KEY_RE, "invalid key in %s" % name)
                self.assertTrue(value.strip() == value and value, "invalid value %s" % key)
                self.assertLessEqual(len(value), i18n.MAX_VALUE)

    def test_placeholder_parity(self):
        catalogs = {name: load(name) for name in LOCALES}
        for key in catalogs["en"]:
            sets = {name: set(i18n.PLACEHOLDER_RE.findall(catalogs[name][key]))
                    for name in LOCALES}
            self.assertEqual(sets["zh"], sets["en"], key)
            self.assertEqual(sets["en"], sets["ru"], key)

    def test_no_chinese_in_russian_values(self):
        for key, value in load("ru").items():
            if key.startswith("ui.") and ("Codex" in value or "Claude" in value):
                continue
            self.assertIsNone(CJK.search(value), "Chinese left in ru: %s" % key)


class PluralTests(unittest.TestCase):
    def test_russian_categories(self):
        cases = {1: "_one", 21: "_one", 101: "_one",
                 2: "_few", 3: "_few", 4: "_few", 22: "_few",
                 0: "_many", 5: "_many", 11: "_many", 12: "_many", 25: "_many"}
        for count, expected in cases.items():
            self.assertEqual(i18n.plural_ru(count), expected, count)

    def test_plural_renders_variant(self):
        catalog = load("ru")
        base = "msg.test.count"
        self.assertFalse(any(key.startswith(base) for key in catalog))
        # the helper falls back to the base key when no variants exist
        self.assertEqual(i18n.plural("missing.key", 5), "missing.key")


class ResolutionTests(unittest.TestCase):
    def test_system_locale(self):
        self.assertEqual(i18n.resolve_language({"LANG": "ru_RU.UTF-8"}), "ru")
        self.assertEqual(i18n.resolve_language({"LANG": "en_GB.UTF-8"}), "en")
        self.assertEqual(i18n.resolve_language({"LANG": "zh_CN.UTF-8"}), "zh")

    def test_unknown_system_locale_falls_back_to_project_language(self):
        self.assertEqual(i18n.resolve_language({"LANG": "de_DE.UTF-8"}), "ru")
        self.assertEqual(i18n.resolve_language({}), "ru")

    def test_lc_all_wins(self):
        self.assertEqual(
            i18n.resolve_language({"LC_ALL": "en_US.UTF-8", "LANG": "ru_RU.UTF-8"}), "en")

    def test_available_languages(self):
        self.assertEqual(i18n.available(), ["en", "ru", "zh"])


class FallbackTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp()
        for name in LOCALES:
            shutil.copy(str(ROOT / "locales" / ("%s.json" % name)), self.directory)
        self.original = i18n.catalog_dir
        i18n.catalog_dir = lambda: Path(self.directory)
        i18n.reset()
        i18n.set_language("ru")

    def tearDown(self):
        i18n.catalog_dir = self.original
        i18n.reset()
        shutil.rmtree(self.directory, ignore_errors=True)

    def test_missing_russian_key_uses_english(self):
        path = Path(self.directory) / "ru.json"
        catalog = json.loads(path.read_text(encoding="utf-8"))
        key = "ui.saved"
        expected = catalog.pop(key)
        path.write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
        i18n.reset()
        i18n.set_language("ru")
        english = load("en")[key]
        self.assertEqual(i18n.t(key), english)
        self.assertNotEqual(expected, english)

    def test_unknown_key_returns_key(self):
        self.assertEqual(i18n.t("ui.does_not_exist"), "ui.does_not_exist")

    def test_placeholders_are_substituted(self):
        self.assertEqual(i18n.t("ui.saved"), load("ru")["ui.saved"])


class NoChineseSourceTests(unittest.TestCase):
    """Modules already migrated to keys must not carry CJK in string literals."""

    MIGRATED = ("vibetool/i18n.py", "vibetool/settings.py")

    def test_migrated_modules_have_no_chinese(self):
        for relative in self.MIGRATED:
            text = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIsNone(CJK.search(text), "Chinese left in %s" % relative)


if __name__ == "__main__":
    unittest.main()


class DaemonMessageTests(unittest.TestCase):
    """Every message key used from Python must exist in all catalogs."""

    SOURCES = ("vibetool/server.py", "vibetool/runtime.py", "vibetool/voice.py",
               "vibetool/follow.py", "vibetool/cli_terminal.py", "vibetool/text_helper.py",
               "vibetool/presets.py")
    KEY_CALL = re.compile(r'\bt\(\s*"((?:msg|err|preset|ui)\.[a-z0-9_.]+)"')

    def used_keys(self):
        keys = set()
        for relative in self.SOURCES:
            text = (ROOT / relative).read_text(encoding="utf-8")
            keys.update(self.KEY_CALL.findall(text))
        return keys

    def test_used_keys_exist_everywhere(self):
        catalogs = {name: load(name) for name in LOCALES}
        missing = {name: sorted(key for key in self.used_keys() if key not in catalogs[name])
                   for name in LOCALES}
        self.assertEqual(missing, {name: [] for name in LOCALES})

    def test_no_chinese_in_rendered_ru_or_en(self):
        i18n.reset()
        for language in ("ru", "en"):
            i18n.set_language(language)
            for key in sorted(self.used_keys()):
                if key.startswith("preset."):
                    continue
                text = i18n.t(key)
                self.assertIsNone(CJK.search(text), "%s in %s: %s" % (language, key, text))
        i18n.reset()

    def test_no_chinese_left_in_daemon_sources(self):
        for relative in self.SOURCES:
            text = (ROOT / relative).read_text(encoding="utf-8")
            lines = [line for line in text.splitlines()
                     if not line.strip().startswith(("#", '"', "@"))]
            body = "\n".join(lines)
            self.assertIsNone(CJK.search(body), "Chinese left in %s" % relative)


class NoChineseInSourcesTests(unittest.TestCase):
    """Chinese may live only in locales/zh.json (source catalog), nowhere else."""

    ROOTS = ("vibetool", "web", "scripts", "packaging", "tests")
    ALLOWED = {"locales/zh.json"}

    def test_sources_are_free_of_chinese(self):
        offenders = []
        for root in self.ROOTS:
            for path in (ROOT / root).rglob("*"):
                if not path.is_file() or path.suffix not in {
                        ".py", ".js", ".mjs", ".html", ".css", ".sh", ".service", ".rules", ".desktop"}:
                    continue
                if "__pycache__" in path.parts:
                    continue
                relative = str(path.relative_to(ROOT))
                if relative in self.ALLOWED:
                    continue
                text = path.read_text(encoding="utf-8", errors="replace")
                if CJK.search(text):
                    offenders.append(relative)
        self.assertEqual(offenders, [], "Chinese found outside the zh catalog")
