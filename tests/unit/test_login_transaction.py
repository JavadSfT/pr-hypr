"""Login regression tests: real shell/TOML with isolated, mocked system services."""
from contextlib import ExitStack
import importlib.util
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
try:
    import tomllib
except ImportError:
    tomllib = None
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts.lib import system_ui as ui
from scripts.lib.theme import native_messages

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('login_agent', ROOT / 'scripts/deploy/target_agent.py')
agent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(agent)


class LoginSyntaxTests(unittest.TestCase):
    @unittest.skipUnless(tomllib, 'TOML regression needs Python 3.11+ (Arch activation runtime)')
    def test_candidate_and_original_multiline_regression(self):
        candidate = (ROOT / 'config/system-ui/greetd.toml').read_bytes()
        agent.structural('pr-hypr/system-ui/greetd.toml', candidate)
        original = (ROOT / 'tests/fixtures/greetd-original.toml').read_text()
        # Original was valid TOML; the production parser is a different boundary.
        self.assertIn('tuigreet', tomllib.loads(original)['default_session']['command'])
        with self.assertRaisesRegex(ValueError, 'Invalid staged'):
            agent.structural('pr-hypr/system-ui/greetd.toml', original.encode())
        with self.assertRaises(tomllib.TOMLDecodeError):
            agent.structural('pr-hypr/system-ui/greetd.toml', b'[default_session]\ncommand = "unfinished')

    def test_greetings_survive_real_shell_as_one_argument(self):
        template = (ROOT / 'config/system-ui/greeter.sh.in').read_text()
        greetings = ['What remains?', 'It\'s "alive"; $(touch INJECTED) `touch INJECTED` $HOME \\ end',
                     '"\' ; # <>&| * ? [ ] ( )', 'Beyond the door — Ω']
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            stub = directory / 'capture'
            stub.write_text('#!/usr/bin/python3\nimport sys,json\nprint(json.dumps(sys.argv[1:]))\n')
            stub.chmod(0o755)
            for greeting in greetings:
                with self.subTest(greeting=greeting):
                    values = native_messages({'login': [greeting], 'boot': [], 'lock': [], 'launcher': []})
                    script = template.replace('@login_message_shell@', shlex.quote(values['login_message']))
                    self.assertEqual(ui.greeter_arguments(script.encode())[5], greeting)
                    script = script.replace('/usr/bin/tuigreet', shlex.quote(str(stub)))
                    result = subprocess.run(['/bin/sh'], input=script, text=True, capture_output=True,
                                            cwd=directory, check=True)
                    args = json.loads(result.stdout)
                    self.assertEqual(args[args.index('--greeting') + 1], greeting)
                    self.assertFalse((directory / 'INJECTED').exists())

    def test_session_resolves_authenticated_home_at_execution(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            home = directory / 'authenticated user\'s "home"'
            config = home / '.config/hypr/hyprland.lua'
            config.parent.mkdir(parents=True)
            config.write_text('-- managed')
            stub = directory / 'hyprland'
            stub.write_text('#!/usr/bin/python3\nimport sys,json\nprint(json.dumps(sys.argv[1:]))\n')
            stub.chmod(0o755)
            script = (ROOT / 'config/system-ui/session.sh').read_text().replace('/usr/bin/Hyprland', shlex.quote(str(stub)))
            result = subprocess.run(['/bin/sh'], input=script, text=True, capture_output=True,
                                    env={'HOME': str(home)}, check=True)
            self.assertEqual(json.loads(result.stdout), ['--config', str(config)])
            config.unlink()
            result = subprocess.run(['/bin/sh'], input=script, text=True, capture_output=True, env={'HOME': str(home)})
            self.assertNotEqual(result.returncode, 0)


class LoginTransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / 'state'
        self.state.mkdir()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        names = ('GREETER', 'UNIT', 'GREETER_SCRIPT', 'SESSION_SCRIPT', 'CHECK_UNIT', 'CHECK_TIMER',
                 'CHECK_LINK', 'ALIAS', 'DEFAULT')
        for name in names:
            self.stack.enter_context(patch.object(ui, name, self.root / name))
        self.stack.enter_context(patch.object(ui, 'STATE', self.state))
        self.stack.enter_context(patch.object(ui, 'MANAGED', tuple(getattr(ui, name) for name in names[:6])))
        self.stack.enter_context(patch.object(ui, 'DATA', ROOT / 'config/system-ui'))
        self.stack.enter_context(patch.object(ui, 'safe'))  # production /etc boundary tested separately
        self.stack.enter_context(patch.object(ui, 'plan_splash', return_value=None))
        self.stack.enter_context(patch.object(ui, 'service_changes', return_value=[]))
        self.command = self.stack.enter_context(patch.object(ui, 'run', side_effect=self.fake_run))
        original_is_file, original_read = Path.is_file, Path.read_text
        def is_file(path):
            if str(path) in ('/usr/lib/systemd/system/greetd.service', '/usr/lib/systemd/system/graphical.target'):
                return True
            return original_is_file(path)
        def read(path, *args, **kw):
            if str(path) == '/usr/lib/systemd/system/greetd.service':
                return '[Install]\nAlias=display-manager.service\n'
            return original_read(path, *args, **kw)
        self.stack.enter_context(patch.object(Path, 'is_file', is_file))
        self.stack.enter_context(patch.object(Path, 'read_text', read))

    def fake_run(self, *args):
        if args == ('systemctl', 'get-default'):
            return 'multi-user.target\n'
        if args[:3] == ('systemctl', 'show', 'greetd.service'):
            return 'argv[]=/usr/bin/greetd --config /etc/greetd/pr-hypr.toml ;'
        return ''

    def assert_no_restart(self):
        self.assertFalse(any(c.args[:2] in (('systemctl', 'restart'), ('systemctl', 'stop'), ('systemctl', 'start'))
                             for c in self.command.call_args_list))

    def test_interrupted_apply_and_rollback_retry(self):
        ui.GREETER.write_text('old')
        directory = ui.backup([ui.GREETER, ui.UNIT])
        ui.GREETER.write_text('half applied')
        ui.UNIT.write_text('partial override')
        with patch.object(ui, 'atomic', side_effect=OSError('disk unavailable')), patch.object(ui, 'event') as log:
            with self.assertRaises(OSError):
                ui.rollback_transaction(directory)
            self.assertTrue((self.state / 'pending').exists())
            self.assertTrue(any('ROLLBACK FAILED' in c.args[0] and '--minimal' in c.args[0] for c in log.call_args_list))
        ui.rollback_transaction(directory)
        self.assertEqual(ui.GREETER.read_text(), 'old')
        self.assertFalse(ui.UNIT.exists())
        self.assertFalse((self.state / 'pending').exists())

    def test_corrupt_backup_stops_before_any_restore_write(self):
        ui.GREETER.write_text('old')
        ui.UNIT.write_text('old unit')
        directory = ui.backup([ui.GREETER, ui.UNIT])
        ui.GREETER.write_text('current')
        (directory / '1').write_text('corrupt')
        with self.assertRaisesRegex(ValueError, 'Corrupt recovery'):
            ui.restore(directory)
        self.assertEqual(ui.GREETER.read_text(), 'current')


if __name__ == '__main__':
    unittest.main()
