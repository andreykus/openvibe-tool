import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class UdevRuleTests(unittest.TestCase):
    def test_uinput_is_available_without_relogin(self):
        rule = (ROOT / "packaging" / "70-vibetool.rules").read_text(encoding="utf-8")
        line = next(line for line in rule.splitlines() if 'KERNEL=="uinput"' in line)
        self.assertIn('TAG+="uaccess"', line)
        self.assertIn('MODE="0660"', line)

    def test_au05_nodes_are_scoped_to_the_device(self):
        rule = (ROOT / "packaging" / "70-vibetool.rules").read_text(encoding="utf-8")
        for line in rule.splitlines():
            if line.startswith("SUBSYSTEM=") and "uinput" not in line:
                self.assertIn('idVendor}=="fff1"', line)
                self.assertIn('idProduct}=="00dd"', line)

    def test_call_recording_tools_are_recommended(self):
        script = (ROOT / "scripts" / "build-deb.sh").read_text(encoding="utf-8")
        line = next(line for line in script.splitlines() if line.startswith("Recommends:"))
        self.assertIn("pulseaudio-utils", line)
        self.assertNotIn("pulseaudio-utils | pipewire-bin", line)

    def test_postinst_does_not_require_a_relogin(self):
        script = (ROOT / "packaging" / "postinst").read_text(encoding="utf-8")
        self.assertNotIn("log out/in", script)
        self.assertNotIn("usermod", script)
        self.assertIn("setfacl", script)


if __name__ == "__main__":
    unittest.main()
