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

    def test_install_copies_a_loadable_package(self):
        target = opencode_plugin.install()
        self.assertEqual(target, Path(self.temp.name) / "opencode" / "plugins" / "vibetool-voice")
        self.assertTrue((target / "package.json").is_file())
        self.assertTrue((target / "gui.cjs").is_file())
        self.assertTrue(opencode_plugin.installed())

    def test_install_replaces_an_older_copy(self):
        target = opencode_plugin.install()
        stale = target / "stale.cjs"
        stale.write_text("old", encoding="utf-8")
        opencode_plugin.install()
        self.assertFalse(stale.exists())

    def test_uninstall_is_idempotent(self):
        self.assertFalse(opencode_plugin.uninstall())
        opencode_plugin.install()
        self.assertTrue(opencode_plugin.uninstall())
        self.assertFalse(opencode_plugin.installed())


if __name__ == "__main__":
    unittest.main()
