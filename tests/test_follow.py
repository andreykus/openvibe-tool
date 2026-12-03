import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from vibetool.config import default_config, migrate, validate
from vibetool.follow import active_window, match_rule, window_info
from vibetool.runtime import Runtime
from vibetool.cli_terminal import launch
from vibetool.presets import presets


def rule(**fields):
    value = dict(id='codex', name='Codex CLI', wm_class='', title='', role='vibetool-codex', profile='codex-cli', layer=0)
    value.update(fields)
    return value


class FollowTests(unittest.TestCase):
    def config(self):
        value = default_config()
        value['profiles']['codex-cli'] = presets()['codex-cli']['profile']
        value['auto_follow'].update(enabled=True, rules=[rule()])
        return value

    def test_migration_preserves_existing_default_and_disables_following(self):
        value = default_config()
        del value['auto_follow']
        value['profiles']['custom'] = value['profiles'].pop('default')
        value['active_profile'] = 'custom'
        migrated = migrate(value)
        self.assertEqual(migrated['auto_follow']['default_profile'], 'custom')
        self.assertFalse(migrated['auto_follow']['enabled'])
        self.assertNotIn('auto_follow', value)

    def test_rule_matches_class_title_role_and_first_rule_wins(self):
        window = dict(id='0x1', wm_class='gnome-terminal-server.Gnome-terminal', title='CODEX CLI — привет', role='vibetool-codex')
        specific = rule(wm_class='gnome-terminal', title='codex cli')
        self.assertEqual(match_rule(window, [specific, rule(id='second')]), specific)
        for fields in [dict(wm_class='terminal'), dict(title='claude'), dict(role='other')]:
            self.assertIsNone(match_rule(window, [rule(**fields)]))
        # Stable roles still match when the CLI changes its title.
        self.assertIsNotNone(match_rule(dict(window, title='A task name'), [rule()]))
        self.assertIsNone(match_rule(dict(window, role=''), [rule()]))

    def test_validation_rejects_catch_all_and_missing_profiles(self):
        for fields in [dict(role=''), dict(profile='missing'), dict(layer=True), dict(layer=4), dict(title='\0')]:
            value = self.config()
            value['auto_follow']['rules'] = [rule(**fields)]
            with self.assertRaises(ValueError):
                validate(value)
        value = self.config()
        value['auto_follow']['default_profile'] = 'missing'
        with self.assertRaises(ValueError):
            validate(value)
        value = self.config()
        value['auto_follow']['rules'].append(rule())
        with self.assertRaises(ValueError):
            validate(value)

    def test_xprop_unicode_properties_and_no_active_window(self):
        output = 'WM_CLASS(STRING) = "gnome-terminal-server", "Gnome-terminal"\n_NET_WM_NAME(UTF8_STRING) = "привет \\"quoted\\""\nWM_WINDOW_ROLE(STRING) = "vibetool-codex"\n'
        with mock.patch('vibetool.follow._query', return_value=output):
            window = window_info('0x123')
        self.assertEqual(window['wm_class'], 'gnome-terminal-server.Gnome-terminal')
        self.assertEqual(window['title'], 'привет "quoted"')
        with mock.patch('vibetool.follow._query', return_value='_NET_ACTIVE_WINDOW(WINDOW): window id # 0x0'):
            self.assertEqual(active_window()['id'], '')
        with self.assertRaises(ValueError):
            window_info('bad;command')

    def test_follow_switch_return_default_and_release_held_without_disk_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'config.json'
            runtime = Runtime(path, simulate=True)
            try:
                value = self.config()
                runtime.save(value)
                before = path.read_bytes()
                runtime.backend.hold_shortcut('RIGHTALT', True, 'top')
                window = dict(id='0x1', wm_class='Gnome-terminal', title='Task', role='vibetool-codex')
                runtime.update_follow(window, value['auto_follow'])
                self.assertEqual(runtime.state()['active_profile'], 'codex-cli')
                self.assertFalse(runtime.backend.held)
                self.assertEqual(runtime.bindings('knob')['single']['keys'], 'CTRL+R')
                runtime.switch({'type': 'layer', 'index': 2})
                runtime.update_follow(dict(window, title='New task title'), value['auto_follow'])
                self.assertEqual(runtime.state()['active_layer'], 2)
                runtime.update_follow(dict(window, id='0x2', role=''), value['auto_follow'])
                self.assertEqual(runtime.state()['active_profile'], 'default')
                self.assertEqual(runtime.state()['active_layer'], 0)
                self.assertEqual(runtime.store.value['active_profile'], 'default')
                self.assertEqual(path.read_bytes(), before)
                runtime.update_follow(window, value['auto_follow'])
                runtime.update_follow(None, value['auto_follow'], available=False, error='probe failed')
                self.assertEqual(runtime.state()['active_profile'], 'default')
                value['auto_follow']['enabled'] = False
                runtime.update_follow(None, value['auto_follow'])
                self.assertIsNone(runtime.follow_selection)
            finally:
                runtime.close()

    def test_cli_presets_do_not_use_workbuddy_voice_or_exit_shortcut(self):
        for pid in ('codex-cli', 'claude-code', 'opencode'):
            bindings = presets()[pid]['profile']['layers'][0]['bindings']
            if pid == 'opencode':
                # built-in push-to-talk, works offline with whisper/sherpa/Vosk
                self.assertEqual(bindings['top']['single']['type'], 'voice')
                self.assertEqual(bindings['top']['single']['operation'], 'ptt')
            else:
                self.assertEqual(bindings['top']['single']['keys'], 'RIGHTALT')
                self.assertEqual(bindings['top']['single']['mode'], 'hold')
            self.assertEqual(bindings['bottom']['single']['keys'], 'ESC')
            self.assertEqual(bindings['middle']['single']['keys'], 'ENTER')
            if pid == 'opencode':
                # rotation runs OpenCode leader commands, not arrows
                self.assertEqual(bindings['ccw']['single']['type'], 'macro')
                self.assertEqual(bindings['cw']['single']['type'], 'macro')
                steps = [step.get('keys') for step in bindings['cw']['single']['steps']]
                self.assertEqual(steps, ['CTRL+X', None, 'C'])
            else:
                self.assertEqual(bindings['ccw']['single']['keys'], 'UP')
                self.assertEqual(bindings['cw']['single']['keys'], 'DOWN')

    def test_desktop_profile_uses_desktop_shortcuts(self):
        bindings = presets()['opencode-desktop']['profile']['layers'][0]['bindings']
        # The app's letter shortcuts do not fire under a Russian layout, so the knob
        # opens the app's own new-session deep link through the helper.
        self.assertEqual(bindings['knob']['single']['type'], 'exec')
        self.assertTrue(bindings['knob']['single']['argv'][-1].endswith('opencode-ctl'))
        self.assertIn('session.new-ui', bindings['knob']['single']['payload'])
        self.assertEqual(bindings['ccw']['single']['keys'], 'ALT+DOWN')
        self.assertEqual(bindings['cw']['single']['keys'], 'ALT+UP')
        # Compact has no keybind, so holding the bottom key calls the helper once.
        self.assertEqual(bindings['bottom']['single']['keys'], 'ESC')
        self.assertEqual(bindings['bottom']['hold']['type'], 'exec')
        self.assertEqual(bindings['top']['single']['type'], 'voice')

    def test_voice_plugin_variants_use_the_plugin_hotkey(self):
        for pid in ('opencode-voice', 'opencode-voice-desktop'):
            top = presets()[pid]['profile']['layers'][0]['bindings']['top']['single']
            # recognition belongs to the application's own plugin
            self.assertEqual(top['type'], 'shortcut')
            self.assertEqual(top['keys'], 'CTRL+R')

    def test_cli_launcher_uses_fixed_role_and_argv(self):
        with mock.patch('vibetool.cli_terminal.executable', return_value='/path/codex'), mock.patch('vibetool.cli_terminal.shutil.which', return_value='/usr/bin/gnome-terminal'), mock.patch('vibetool.cli_terminal.subprocess.run') as popen:
            launch('codex', ['--resume'], '/tmp/project with spaces')
            argv = popen.call_args[0][0]
            self.assertIn('--role=vibetool-codex', argv)
            self.assertIn('--working-directory=/tmp/project with spaces', argv)
            self.assertEqual(argv[-3:], ['--', '/path/codex', '--resume'])
            self.assertNotIn('shell', popen.call_args[1])
        with mock.patch('vibetool.cli_terminal.executable', return_value='/path/opencode'), \
                mock.patch('vibetool.cli_terminal.shutil.which', return_value='/usr/bin/gnome-terminal'), \
                mock.patch('vibetool.cli_terminal.subprocess.run') as popen:
            launch('opencode')
            argv = popen.call_args[0][0]
            self.assertIn('--role=vibetool-opencode', argv)
            self.assertIn('/path/opencode', argv)
        with self.assertRaises(ValueError):
            launch('unknown')

    def test_cli_binary_is_found_in_opencode_bin(self):
        from vibetool import cli_terminal
        with tempfile.TemporaryDirectory() as home:
            binary = Path(home, ".opencode", "bin", "opencode")
            binary.parent.mkdir(parents=True)
            binary.write_text("#!/bin/sh\n", encoding="utf-8")
            binary.chmod(0o755)
            with mock.patch.dict(os.environ, {"HOME": home}), \
                    mock.patch.object(cli_terminal.shutil, "which", return_value=None):
                self.assertEqual(cli_terminal.executable("opencode"), str(binary))


class DesktopLauncherTests(unittest.TestCase):
    def test_desktop_binary_is_resolved_and_spawned(self):
        from vibetool import cli_terminal
        with mock.patch.object(cli_terminal, "desktop_executable", return_value="/opt/OpenCode/ai.opencode"), \
                mock.patch.object(cli_terminal.subprocess, "Popen") as popen:
            cli_terminal.launch("opencode-desktop", ["--flag"])
        argv = popen.call_args[0][0]
        self.assertEqual(argv, ["/opt/OpenCode/ai.opencode", "--flag"])
        self.assertNotIn("shell", popen.call_args[1])

    def test_missing_desktop_binary_is_reported(self):
        from vibetool import cli_terminal
        with mock.patch.object(cli_terminal, "desktop_executable", return_value=None):
            with self.assertRaises(ValueError):
                cli_terminal.launch("opencode-desktop")


class ProfileActivationTests(unittest.TestCase):
    def test_launcher_activates_matching_profile(self):
        from vibetool import cli_terminal
        calls = []
        with mock.patch.object(cli_terminal, "activate_profile", side_effect=calls.append), \
                mock.patch.object(cli_terminal, "executable", return_value="/path/codex"), \
                mock.patch.object(cli_terminal.shutil, "which", return_value="/usr/bin/gnome-terminal"), \
                mock.patch.object(cli_terminal.subprocess, "run"):
            cli_terminal.launch("codex")
            cli_terminal.launch("opencode")
        self.assertEqual(calls, ["codex-cli", "opencode"])

    def test_desktop_launcher_activates_its_profile(self):
        from vibetool import cli_terminal
        calls = []
        with mock.patch.object(cli_terminal, "activate_profile", side_effect=calls.append), \
                mock.patch.object(cli_terminal, "desktop_executable", return_value="/opt/OpenCode/ai.opencode"), \
                mock.patch.object(cli_terminal.subprocess, "Popen"):
            cli_terminal.launch("opencode-desktop")
        self.assertEqual(calls, ["opencode-desktop"])


class LauncherErrorTests(unittest.TestCase):
    def test_missing_opencode_binary_is_reported(self):
        from vibetool import cli_terminal
        with mock.patch.object(cli_terminal, "executable", return_value=None), \
                mock.patch.object(cli_terminal.shutil, "which", return_value="/usr/bin/gnome-terminal"):
            with self.assertRaises(ValueError):
                cli_terminal.launch("opencode")

    def test_missing_terminal_is_reported(self):
        from vibetool import cli_terminal
        with mock.patch.object(cli_terminal, "executable", return_value="/usr/bin/opencode"), \
                mock.patch.object(cli_terminal.shutil, "which", return_value=None):
            with self.assertRaises(ValueError):
                cli_terminal.launch("opencode")
