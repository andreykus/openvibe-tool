import os
import subprocess
import sys
import tempfile
import threading
import unittest.mock
import unittest
from pathlib import Path

from vibetool.actions import ActionRunner

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


class StubRunner(ActionRunner):
    def __init__(self):
        super().__init__(backend=None, bus=type("Bus", (), {"publish": lambda *a, **k: None})(),
                         text=None, switch=None, voice=None)


class ExecActionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.runner = StubRunner()

    def tearDown(self):
        self.runner.stopping.set()
        self.directory.cleanup()

    def script(self, body):
        path = Path(self.directory.name) / "stub.sh"
        path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
        path.chmod(0o755)
        return str(path)

    def action(self, body, **extra):
        return dict({"type": "exec", "argv": [self.script(body)], "payload": '{"op":"x"}'}, **extra)

    def test_round_trip_success(self):
        action = self.action('cat >/dev/null; echo \'{"ok":true}\'')
        self.runner._exec(action, threading.Event())

    def test_non_zero_exit_fails(self):
        with self.assertRaises(RuntimeError):
            self.runner._exec(self.action("exit 3"), threading.Event())

    def test_timeout_kills_the_process(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            self.runner._exec(self.action("sleep 5", timeout_s=1), threading.Event())

    def test_oversized_output_fails(self):
        with self.assertRaises(ValueError):
            self.runner._exec(self.action("head -c 70000 /dev/zero | tr '\\0' 'a'"), threading.Event())

    def test_payload_is_passed_on_stdin(self):
        target = Path(self.directory.name) / "payload.txt"
        action = self.action("cat > %s" % target)
        self.runner._exec(action, threading.Event())
        self.assertEqual(target.read_text(encoding="utf-8"), '{"op":"x"}')

    def test_simulation_does_not_spawn(self):
        runner = ActionRunner(backend=None, bus=type("Bus", (), {"publish": lambda *a, **k: None})(),
                              text=None, switch=None, voice=None, simulate=True)
        try:
            with unittest.mock.patch("vibetool.actions.subprocess.run") as run:
                runner._execute({"type": "exec", "argv": ["/bin/true"], "payload": "{}"}, threading.Event())
            run.assert_not_called()
        finally:
            runner.stopping.set()


class OpenCodeCtlTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.bindir = Path(self.directory.name)
        self.argv_file = self.bindir / "argv.txt"
        fake = self.bindir / "opencode"
        fake.write_text("#!/bin/sh\nprintf '%%s' \"$*\" > %s\necho '{\"ok\":true}'\n" % self.argv_file,
                        encoding="utf-8")
        fake.chmod(0o755)
        self.opened_file = self.bindir / "opened.txt"
        opener = self.bindir / "xdg-open"
        opener.write_text("#!/bin/sh\nprintf '%%s' \"$1\" > %s\n" % self.opened_file,
                          encoding="utf-8")
        opener.chmod(0o755)
        self.env = dict(os.environ, PATH="%s:%s" % (self.bindir, os.environ["PATH"]))

    def tearDown(self):
        self.directory.cleanup()

    def call(self, payload):
        return subprocess.run([sys.executable, str(SCRIPTS / "opencode-ctl.py")], input=payload,
                              text=True, capture_output=True, env=self.env)

    def test_session_new_maps_to_post_session(self):
        result = self.call('{"op":"session.new"}')
        self.assertEqual(result.returncode, 0)
        self.assertIn('"ok": true', result.stdout)
        self.assertEqual(self.argv_file.read_text(encoding="utf-8"), "api POST /api/session")

    def test_session_list_maps_to_get_session(self):
        result = self.call('{"op":"session.list"}')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.argv_file.read_text(encoding="utf-8"), "api GET /api/session")

    def test_compact_with_an_explicit_id(self):
        result = self.call('{"op":"session.compact","id":"abc"}')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.argv_file.read_text(encoding="utf-8"),
                         "api POST /api/session/abc/compact -d {}")

    def test_compact_without_id_uses_the_newest_session(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        bindir = Path(directory.name)
        argv_file = bindir / "argv.txt"
        fake = bindir / "opencode"
        fake.write_text(
            "#!/bin/sh\n"
            "printf '%%s\\n' \"$*\" >> %s\n"
            "if [ \"$*\" = 'api GET /api/session' ]; then\n"
            "  echo '{\"data\":[{\"id\":\"old\",\"time\":{\"updated\":1}},{\"id\":\"fresh\",\"time\":{\"updated\":2}}]}'\n"
            "else echo '{\"ok\":true}'; fi\n" % argv_file,
            encoding="utf-8")
        fake.chmod(0o755)
        env = dict(os.environ, PATH="%s:%s" % (bindir, os.environ["PATH"]))
        result = subprocess.run([sys.executable, str(SCRIPTS / "opencode-ctl.py")],
                                input='{"op":"session.compact"}', text=True, capture_output=True, env=env)
        self.assertEqual(result.returncode, 0, result.stdout)
        calls = argv_file.read_text(encoding="utf-8").splitlines()
        self.assertEqual(calls, ["api GET /api/session",
                                 "api POST /api/session/fresh/compact -d {}"])

    def test_new_ui_with_an_explicit_directory(self):
        result = self.call('{"op":"session.new-ui","directory":"/tmp/project"}')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('"ok": true', result.stdout)
        self.assertEqual(self.opened_file.read_text(encoding="utf-8"),
                         "opencode://new-session?directory=%2Ftmp%2Fproject")

    def test_new_ui_uses_the_active_project(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        bindir = Path(directory.name)
        fake = bindir / "opencode"
        fake.write_text(
            "#!/bin/sh\n"
            "if [ \"$*\" = 'api GET /api/project' ]; then\n"
            "  echo '{\"data\":[{\"canonical\":\"/tmp/old\",\"time\":{\"active\":1}},"
            "{\"canonical\":\"/tmp/current\",\"time\":{\"active\":9}}]}'\n"
            "else echo '{\"ok\":true}'; fi\n", encoding="utf-8")
        fake.chmod(0o755)
        opened_file = bindir / "opened.txt"
        opener = bindir / "xdg-open"
        opener.write_text("#!/bin/sh\nprintf '%%s' \"$1\" > %s\n" % opened_file, encoding="utf-8")
        opener.chmod(0o755)
        env = dict(os.environ, PATH="%s:%s" % (bindir, os.environ["PATH"]))
        result = subprocess.run([sys.executable, str(SCRIPTS / "opencode-ctl.py")],
                                input='{"op":"session.new-ui"}', text=True, capture_output=True, env=env)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(opened_file.read_text(encoding="utf-8"),
                         "opencode://new-session?directory=%2Ftmp%2Fcurrent")

    def test_unknown_operation(self):
        result = self.call('{"op":"nope"}')
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown operation", result.stdout)

    def test_missing_binary(self):
        env = dict(os.environ, PATH="/nonexistent", HOME="/nonexistent")
        result = subprocess.run([sys.executable, str(SCRIPTS / "opencode-ctl.py")],
                                input='{"op":"session.new"}', text=True, capture_output=True, env=env)
        self.assertEqual(result.returncode, 3)
        self.assertIn("opencode not found", result.stdout)


if __name__ == "__main__":
    unittest.main()
