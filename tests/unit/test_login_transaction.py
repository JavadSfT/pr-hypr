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

    def test_unsupported_options_and_colors_fail(self):
        original = (ROOT / 'config/system-ui/greeter.sh').read_bytes()
        for candidate in (original.replace(b'--time', b'--made-up'),
                          original.replace(b'border=red', b'border=unsupported')):
            with self.assertRaisesRegex(ValueError, 'Unsupported tuigreet'):
                ui.greeter_arguments(candidate)

    def test_native_probe_is_unprivileged_and_negative_control_checks_order(self):
        candidate = (ROOT / 'config/system-ui/greetd.toml').read_bytes()
        seen = []
        def native(args, **kw):
            seen.append((args, kw))
            text = Path(args[2]).read_bytes()
            return SimpleNamespace(returncode=1, stderr=('could not parse vt number: invalid digit' if text.startswith(b'[terminal]') else 'default_session contains no command'))
        with patch.object(ui, 'run', return_value='greetd future-release\n--config --vt'), \
                patch.object(ui.pwd, 'getpwnam', return_value=SimpleNamespace(pw_uid=65534, pw_gid=65534)), \
                patch.object(ui.subprocess, 'run', side_effect=native):
            ui.native_greetd(candidate)
            self.assertEqual(len(seen), 3)
            self.assertTrue(all(kw['user'] == 65534 and kw['extra_groups'] == [] for _, kw in seen))
            self.assertTrue(all('--vt' in args and args[-1] == 'pr-hypr-invalid-vt' for args, _ in seen))
        with patch.object(ui, 'run', return_value='--config --vt'), \
                patch.object(ui.subprocess, 'run', return_value=SimpleNamespace(returncode=1, stderr='could not parse vt number: invalid digit')):
            with self.assertRaisesRegex(ValueError, 'ordering changed'):
                ui.native_greetd(candidate)

    def test_native_parser_rejects_candidate_and_missing_capabilities(self):
        for help_text, responses, expected in (
                ('--config --vt', ['could not parse vt number: invalid digit', 'no default_session specified', 'illegal character'], 'rejected candidate'),
                ('greetd --help', [], 'lacks the config/VT capabilities')):
            with patch.object(ui, 'run', return_value=help_text), \
                    patch.object(ui.subprocess, 'run', side_effect=[SimpleNamespace(returncode=1, stderr=s) for s in responses]):
                with self.assertRaisesRegex(ValueError, expected):
                    ui.native_greetd(b'bad candidate')

    def test_invalid_executable_and_permissions(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / 'missing'
            with self.assertRaisesRegex(ValueError, 'Missing required'):
                ui.trusted(path, executable=True)
            path.write_text('data')
            path.chmod(0o777)
            with self.assertRaisesRegex(ValueError, 'Unsafe ownership or permissions'):
                ui.trusted(path, executable=True)

    def test_missing_dependency_aborts_preflight(self):
        with patch.object(ui, 'run', return_value=''), \
                patch.object(ui, 'trusted', side_effect=ValueError('Missing required file: /usr/bin/tuigreet')), \
                patch.object(ui, 'backup') as backup:
            with self.assertRaisesRegex(ValueError, 'Missing required'):
                ui.validate_login([])
            backup.assert_not_called()

    def test_tuigreet_uses_stderr_help_without_version_assumptions(self):
        args = ui.greeter_arguments((ROOT / 'config/system-ui/greeter.sh').read_bytes())
        def tool(arguments, **kwargs):
            if '--version' in arguments:
                raise AssertionError('Capability checks must not depend on version output')
            return subprocess.CompletedProcess(arguments, 0, '',
                'Usage: tuigreet [OPTIONS]\n--time --width --greeting --theme --cmd\n')
        with patch.object(ui.subprocess, 'run', side_effect=tool):
            ui.validate_tuigreet(args)

    def test_unlisted_tuigreet_release_is_accepted_when_required_options_work(self):
        args = ui.greeter_arguments((ROOT / 'config/system-ui/greeter.sh').read_bytes())
        def tool(arguments, **kwargs):
            if '--version' in arguments:
                return subprocess.CompletedProcess(arguments, 0, 'tuigreet 99.0.0 (future-target)\nCopyright notice\n', '')
            return subprocess.CompletedProcess(arguments, 0, '', '--time --width --greeting --theme --cmd\n')
        failure = None
        with patch.object(ui.subprocess, 'run', side_effect=tool):
            try:
                ui.validate_tuigreet(args)
            except ValueError as error:
                failure = str(error)
        self.assertIsNone(failure, f'Capable release rejected by version: {failure}')

    def test_tuigreet_banner_fix_still_rejects_missing_cli_options(self):
        args = ui.greeter_arguments((ROOT / 'config/system-ui/greeter.sh').read_bytes())
        def tool(arguments, **kwargs):
            if '--version' in arguments:
                return subprocess.CompletedProcess(arguments, 0, 'tuigreet 0.11.1 (x86_64-unknown-linux-gnu)\nCopyright notice\n', '')
            return subprocess.CompletedProcess(arguments, 0, '', '--time --width --greeting --cmd\n')
        with patch.object(ui.subprocess, 'run', side_effect=tool):
            with self.assertRaisesRegex(ValueError, 'lacks required options'):
                ui.validate_tuigreet(args)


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
        self.stack.enter_context(patch.object(ui, 'validate_login'))  # native preflight tested separately
        self.stack.enter_context(patch.object(ui, 'plan_splash', return_value=None))
        self.stack.enter_context(patch.object(ui, 'service_changes', return_value=[]))
        self.stack.enter_context(patch.object(ui, 'greeter_alive', return_value=True))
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

    def test_fresh_arch_files_modes_and_next_boot_journal(self):
        ui.activate()
        self.assertTrue(ui.GREETER.exists())
        self.assertEqual(ui.GREETER_SCRIPT.stat().st_mode & 0o777, 0o755)
        self.assertEqual(ui.SESSION_SCRIPT.stat().st_mode & 0o777, 0o755)
        self.assertTrue((self.state / 'awaiting-boot').is_file())
        self.assertFalse((self.state / 'pending').exists())
        self.assert_no_restart()

    def test_existing_installation_failure_rolls_back_mode_owner_and_alias(self):
        ui.GREETER.write_text('working before')
        ui.GREETER.chmod(0o640)
        ui.ALIAS.symlink_to('/usr/lib/systemd/system/other.service')
        old = ui.GREETER.stat()
        self.command.side_effect = lambda *a: (_ for _ in ()).throw(ValueError('daemon reload failed')) if a[:2] == ('systemd-analyze', 'verify') else self.fake_run(*a)
        with self.assertRaisesRegex(ValueError, 'daemon reload'):
            ui.activate()
        self.assertEqual(ui.GREETER.read_text(), 'working before')
        self.assertEqual(ui.GREETER.stat().st_mode & 0o777, 0o640)
        self.assertEqual((ui.GREETER.stat().st_uid, ui.GREETER.stat().st_gid), (old.st_uid, old.st_gid))
        self.assertEqual(os.readlink(ui.ALIAS), '/usr/lib/systemd/system/other.service')
        self.assertFalse((self.state / 'pending').exists())
        self.assertFalse(ui.GREETER_SCRIPT.exists())
        self.assert_no_restart()

    def test_repeated_awaiting_deployment_does_not_replace_backup(self):
        ui.activate()
        before = (self.state / 'awaiting-boot').read_text()
        self.command.side_effect = lambda *a: 'graphical.target\n' if a == ('systemctl', 'get-default') else self.fake_run(*a)
        stat = Path.stat
        def root_owned(path, *args, **kw):
            info = stat(path, *args, **kw)
            if path in ui.MANAGED:
                fields = list(info)
                fields[4] = 0
                return os.stat_result(fields)
            return info
        with patch.object(Path, 'stat', root_owned):
            ui.activate()
        self.assertEqual((self.state / 'awaiting-boot').read_text(), before)
        self.assertEqual(len(list(self.state.glob('backup-*'))), 1)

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

    def test_health_catches_delayed_crash_and_restart_loop(self):
        good = 'ActiveState=active\nSubState=running\nResult=success\nNRestarts=0\nExecMainStatus=0'
        bad = good.replace('Result=success', 'Result=start-limit-hit').replace('ActiveState=active', 'ActiveState=failed')
        for second in (bad, good.replace('NRestarts=0', 'NRestarts=2')):
            self.command.side_effect = [good, second]
            with patch.object(ui.time, 'sleep'):
                with self.assertRaises(ValueError):
                    ui.login_health(samples=2)
        self.command.side_effect = [good] * 3 + ['']
        with patch.object(ui.time, 'sleep'):
            ui.login_health(samples=3)

    def boot_journal(self):
        directory = ui.backup([ui.GREETER, ui.UNIT])
        ui.atomic(directory / 'boot-id', b'previous-boot', 0o600)
        ui.atomic(self.state / 'awaiting-boot', directory.name.encode(), 0o600)
        (self.state / 'pending').unlink()
        return directory

    def test_boot_success_commits_and_is_idempotent(self):
        directory = self.boot_journal()
        with patch.object(ui, 'login_health') as health:
            ui.boot_check()
            ui.boot_check()
        health.assert_called_once()
        self.assertTrue((directory / 'healthy').exists())
        self.assertFalse((self.state / 'awaiting-boot').exists())

    def test_boot_failure_with_graphical_session_restores_without_restart(self):
        ui.GREETER.write_text('known previous')
        directory = self.boot_journal()
        ui.GREETER.write_text('bad')
        with patch.object(ui, 'login_health', side_effect=ValueError('start-limit-hit')), \
                patch.object(ui, 'graphical_sessions', return_value=True):
            ui.boot_check()
        self.assertEqual(ui.GREETER.read_text(), 'known previous')
        self.assertTrue((directory / 'rolled-back').exists())
        self.assert_no_restart()

    def test_boot_failure_without_backup_selection_uses_minimal_once(self):
        directory = self.boot_journal()
        with patch.object(ui, 'login_health', side_effect=[ValueError('parse error'), None]), \
                patch.object(ui, 'graphical_sessions', return_value=False), \
                patch.object(ui, 'unit_status', return_value='failed'), patch.object(ui, 'minimal_login') as minimal:
            ui.boot_check()
        minimal.assert_called_once()
        self.assertTrue((directory / 'boot-attempted').exists())

    def test_pending_boot_recovers_instead_of_checking_half_applied_files(self):
        ui.GREETER.write_text('old')
        directory = ui.backup([ui.GREETER])
        ui.GREETER.write_text('half applied')
        with patch.object(ui, 'graphical_sessions', return_value=True), patch.object(ui, 'login_health') as health:
            ui.boot_check()
        health.assert_not_called()
        self.assertEqual(ui.GREETER.read_text(), 'old')
        self.assertTrue((directory / 'rolled-back').exists())

    def test_corrupt_backup_stops_before_any_restore_write(self):
        ui.GREETER.write_text('old')
        ui.UNIT.write_text('old unit')
        directory = ui.backup([ui.GREETER, ui.UNIT])
        ui.GREETER.write_text('current')
        (directory / '1').write_text('corrupt')
        with self.assertRaisesRegex(ValueError, 'Corrupt recovery'):
            ui.restore(directory)
        self.assertEqual(ui.GREETER.read_text(), 'current')

    def test_candidate_rejection_leaves_working_login_unchanged(self):
        ui.GREETER.write_text('working')
        with patch.object(ui, 'validate_login', side_effect=ValueError('bad candidate')):
            with self.assertRaisesRegex(ValueError, 'bad candidate'):
                ui.activate()
        self.assertEqual(ui.GREETER.read_text(), 'working')
        self.assertEqual(list(self.state.glob('backup-*')), [])

    @unittest.skipUnless(tomllib, 'TOML regression needs Python 3.11+ (Arch activation runtime)')
    def test_minimal_recovery_preserves_backups_and_defers_service_start(self):
        ui.GREETER.write_text('broken')
        previous = ui.backup([ui.GREETER])
        ui.atomic(self.state / 'latest', previous.name.encode(), 0o600)
        with patch.object(ui, 'trusted'), patch.object(ui, 'native_greetd'), \
                patch.object(ui, 'validate_units'), \
                patch.object(ui.pwd, 'getpwnam', return_value=SimpleNamespace(pw_uid=999)):
            self.command.side_effect = lambda *a, **kw: '--time --cmd' if a == ('/usr/bin/tuigreet', '--help') else self.fake_run(*a)
            ui.minimal_login()
        config = tomllib.loads(ui.GREETER.read_text())
        self.assertEqual(config['default_session']['command'], '/usr/bin/tuigreet --time --cmd /usr/bin/Hyprland')
        self.assertTrue(previous.exists())
        self.assertEqual((self.state / 'latest').read_text(), previous.name)
        self.assertFalse((self.state / 'pending').exists())
        self.assert_no_restart()

    def test_missing_greeter_and_journal_errors_are_unhealthy(self):
        good = 'ActiveState=active\nSubState=running\nResult=success\nNRestarts=0\nExecMainStatus=0'
        self.command.side_effect = [good]
        with patch.object(ui, 'greeter_alive', return_value=False), \
                patch.object(ui, 'graphical_sessions', return_value=False):
            with self.assertRaisesRegex(ValueError, 'No running tuigreet'):
                ui.login_health(samples=1)
        self.command.side_effect = [good, 'unable to read default_session.command: configuration error']
        with self.assertRaisesRegex(ValueError, 'journal contains'):
            ui.login_health(samples=1)

    def test_unknown_session_state_does_not_prevent_file_recovery(self):
        ui.GREETER.write_text('old')
        self.boot_journal()
        ui.GREETER.write_text('bad')
        with patch.object(ui, 'login_health', side_effect=ValueError('failed')), \
                patch.object(ui, 'graphical_sessions', side_effect=OSError('loginctl unavailable')):
            ui.boot_check()
        self.assertEqual(ui.GREETER.read_text(), 'old')
        self.assert_no_restart()

    def test_same_boot_health_is_deferred(self):
        directory = self.boot_journal()
        ui.atomic(directory / 'boot-id', Path('/proc/sys/kernel/random/boot_id').read_bytes(), 0o600)
        with patch.object(ui, 'login_health') as health:
            ui.boot_check()
        health.assert_not_called()
        self.assertTrue((self.state / 'awaiting-boot').exists())

    def test_interrupted_guard_requires_manual_recovery_without_looping(self):
        directory = self.boot_journal()
        ui.atomic(directory / 'boot-attempted', b'previous attempt', 0o600)
        with patch.object(ui, 'login_health') as health:
            with self.assertRaisesRegex(ValueError, 'already attempted once'):
                ui.boot_check()
        health.assert_not_called()
        self.assertTrue((self.state / 'awaiting-boot').exists())
        self.assert_no_restart()


if __name__ == '__main__':
    unittest.main()
