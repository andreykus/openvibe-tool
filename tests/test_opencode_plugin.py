import json
import os
import tempfile
import unittest
from pathlib import Path

from vibetool import opencode_plugin


class OpenCodePluginInstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.previous = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = self.temp.name

    def tearDown(self):
        if self.previous is None:
            os.environ.pop("XDG_CONFIG_HOME", None)
        else:
            os.environ["XDG_CONFIG_HOME"] = self.previous
        self.temp.cleanup()

    def manifest(self):
        target = Path(self.temp.name) / "opencode" / "plugins" / "vibetool-voice" / "package.json"
        return json.loads(target.read_text(encoding="utf-8"))

    def cli(self):
        path = Path(self.temp.name) / "opencode" / "cli.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def test_install_both_copies_both_parts(self):
        target, warning = opencode_plugin.install()
        self.assertIsNone(warning)
        self.assertEqual(target, Path(self.temp.name) / "opencode" / "plugins" / "vibetool-voice")
        self.assertTrue((target / "package.json").is_file())
        self.assertTrue((target / "gui.cjs").is_file())
        self.assertTrue((target / "tui.tsx").is_file())
        self.assertEqual(set(self.manifest()["exports"]), {"./gui-experimental", "./tui"})
        self.assertFalse((Path(self.temp.name) / "opencode" / "cli.json").exists())
        self.assertTrue(opencode_plugin.installed())

    def test_install_desktop_copies_only_the_gui_part(self):
        target, warning = opencode_plugin.install("desktop")
        self.assertIsNone(warning)
        self.assertTrue((target / "gui.cjs").is_file())
        self.assertFalse((target / "tui.tsx").exists())
        self.assertEqual(self.manifest()["exports"], {"./gui-experimental": "./gui.cjs"})
        self.assertEqual(self.manifest()["files"], ["gui.cjs"])
        self.assertFalse((Path(self.temp.name) / "opencode" / "cli.json").exists())

    def test_install_console_copies_only_the_tui_part_and_registers(self):
        target, warning = opencode_plugin.install("console")
        self.assertIsNone(warning)
        self.assertTrue((target / "tui.tsx").is_file())
        self.assertFalse((target / "gui.cjs").exists())
        self.assertEqual(self.manifest()["exports"], {"./tui": "./tui.tsx"})
        self.assertEqual(self.cli()["plugins"], ["./plugins/vibetool-voice"])

    def test_console_keeps_other_cli_settings(self):
        path = Path(self.temp.name) / "opencode" / "cli.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"theme": {"name": "cursor"},
                                    "plugins": ["other-package"]}), encoding="utf-8")
        opencode_plugin.install("console")
        data = self.cli()
        self.assertEqual(data["theme"], {"name": "cursor"})
        self.assertEqual(data["plugins"], ["other-package", "./plugins/vibetool-voice"])

    def test_console_installation_is_idempotent(self):
        opencode_plugin.install("console")
        opencode_plugin.install("console")
        self.assertEqual(self.cli()["plugins"], ["./plugins/vibetool-voice"])

    def test_switch_to_desktop_removes_the_tui_registration(self):
        opencode_plugin.install("console")
        opencode_plugin.install("desktop")
        self.assertNotIn("./plugins/vibetool-voice", self.cli().get("plugins", []))

    def test_invalid_cli_is_reported_and_left_untouched(self):
        path = Path(self.temp.name) / "opencode" / "cli.json"
        path.parent.mkdir(parents=True)
        path.write_text("{ not json", encoding="utf-8")
        target, warning = opencode_plugin.install("console")
        self.assertTrue((target / "tui.tsx").is_file())
        self.assertIn("cli.json", warning)
        self.assertEqual(path.read_text(encoding="utf-8"), "{ not json")

    def test_install_replaces_an_older_copy(self):
        target, _ = opencode_plugin.install()
        stale = target / "stale.cjs"
        stale.write_text("old", encoding="utf-8")
        opencode_plugin.install()
        self.assertFalse(stale.exists())

    def test_uninstall_is_idempotent_and_unregisters(self):
        self.assertFalse(opencode_plugin.uninstall())
        opencode_plugin.install("console")
        self.assertTrue(opencode_plugin.uninstall())
        self.assertFalse(opencode_plugin.installed())
        self.assertNotIn("./plugins/vibetool-voice", self.cli().get("plugins", []))

    def test_unknown_target_is_rejected(self):
        with self.assertRaises(ValueError):
            opencode_plugin.parts("mobile")


if __name__ == "__main__":
    unittest.main()
