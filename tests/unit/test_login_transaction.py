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


if __name__ == '__main__':
    unittest.main()
