import argparse
import importlib.util
import os
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('install_cli',ROOT/'scripts/framework.py')
f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name)
        agent=self.base/'fake_agent.py'
        agent.write_text('from pathlib import Path\nclass Worker:\n def dispatch(self,request): return {"stage":"staging/mock", "path":'+repr(str(self.base/'stage'))+'}\n def apply(self,request): return {"messages":["test only"]}\n')
        (self.base/'stage').mkdir()
        original=Path.read_text
        def read(path,*args,**kw):
            if str(path)=='/etc/os-release': return 'ID=arch\n'
            return original(path,*args,**kw)
        self.addCleanup(patch.stopall)
        patch.object(f,'check').start()
        patch.object(f,'output').start()
        patch.object(f,'AGENT',agent).start()
        patch.object(f.os,'getuid',return_value=1000).start()
        patch.object(Path,'read_text',read).start()
        self.commands = patch.object(f, 'command').start()
        self.args=argparse.Namespace(profile='vm',with_apps=False,with_system_ui=False,with_development=False,with_aur=False,aur_helper=None,dry_run=False,config_only=False,approve_upgrade=True,retain=10)

    def test_pacman_plan_and_full_upgrade_only(self):
        f.install(self.args)
        calls=[c.args[0] for c in self.commands.call_args_list]
        self.assertEqual(calls[0][:2],['pacman','-Si'])
        self.assertEqual(calls[1][:4],['sudo','pacman','-Syu','--needed'])
        self.assertTrue(all('--noconfirm' not in args and '-Sy' not in args for args in calls))

    def test_system_ui_is_installed_as_an_unprivileged_makepkg_build(self):
        self.args.with_system_ui = True
        f.install(self.args)
        calls = [call.args[0] for call in self.commands.call_args_list]
        self.assertIn('base-devel', calls[1])
        self.assertIn('plymouth', calls[1])
        self.assertEqual(calls[2], ['makepkg', '--install'])
        self.assertTrue(self.commands.call_args_list[2].kwargs['cwd'].name.startswith('pr-hypr-system-ui-'))

    def test_explicit_upgrade_approval_required(self):
        self.args.approve_upgrade=False
        with self.assertRaises(ValueError):f.install(self.args)
        self.commands.assert_not_called()

    def test_config_only_never_calls_package_manager(self):
        self.args.config_only=True
        f.install(self.args)
        self.commands.assert_not_called()

    def test_aur_is_opt_in_and_helper_is_selected(self):
        self.args.with_apps=True
        f.install(self.args)
        self.assertEqual(self.commands.call_count,2)
        self.commands.reset_mock()
        self.args.with_aur=True;self.args.aur_helper='paru'
        with patch.object(f.shutil,'which',return_value='/usr/bin/paru'):
            f.install(self.args)
        last=self.commands.call_args_list[-1].args[0]
        self.assertEqual(last[:3],['paru','-S','--needed'])
        self.assertIn('spotify',last)

    def test_missing_aur_helper_fails_before_upgrading(self):
        self.args.with_apps=True;self.args.with_aur=True;self.args.aur_helper='paru'
        with patch.object(f.shutil,'which',return_value=None):
            with self.assertRaises(ValueError):f.install(self.args)
        self.commands.assert_not_called()

    def test_package_failure_stops_before_config_install(self):
        self.commands.side_effect=OSError('repository unreachable')
        with self.assertRaises(OSError):f.install(self.args)
        self.assertEqual(list((self.base/'stage').iterdir()),[])

    def test_root_install_refused(self):
        with patch.object(f.os,'getuid',return_value=0):
            with self.assertRaises(ValueError):f.install(self.args)
        self.commands.assert_not_called()

    def test_yes_mode_authenticates_once_and_confirms_install(self):
        self.args.yes = True
        self.args.with_system_ui = True
        def result(args, **options):
            if args == ['makepkg']:
                (options['cwd'] / 'pr-hypr-void-system-ui-1-1-any.pkg.tar.zst').write_bytes(b'isolated archive')
            if args == ['makepkg', '--packagelist']:
                return SimpleNamespace(stdout=str(options['cwd'] / 'pr-hypr-void-system-ui-1-1-any.pkg.tar.zst') + '\n')
            return SimpleNamespace(stdout='')
        self.commands.side_effect = result
        f.install(self.args)
        calls = [call.args[0] for call in self.commands.call_args_list]
        self.assertEqual(calls[0], ['sudo', '-v'])
        self.assertEqual(calls[-1], ['sudo', '-k'])
        install = next(args for args in calls if '-Syu' in args)
        self.assertEqual(install[:4], ['sudo', '-n', 'pacman', '-Syu'])
        self.assertIn('--noconfirm', install)
        package = next(args for args in calls if '-U' in args)
        self.assertEqual(package[:4], ['sudo', '-n', 'pacman', '-U'])
        self.assertFalse(any('--install' in args for args in calls if args[0] == 'makepkg'))

    def test_remote_root_alias_is_rejected_before_bootstrap_sudo(self):
        self.args.full_dev = self.args.yes = True
        target = dict(PROFILE='vm', SSH_USER='', SSH_HOST='mock')
        generated = []
        with patch.object(f, 'development_startup', side_effect=lambda t, command, token, sync: generated.append(command)):
            f.provision_target(target, self.args, lambda: None)
        binaries = self.base / 'bin'
        binaries.mkdir()
        marker = self.base / 'privileged'
        for name, body in (('grep', 'exit 0'), ('id', 'echo 0'),
                           ('sudo', 'touch "$BOOTSTRAP_MARKER"'), ('python3', 'touch "$BOOTSTRAP_MARKER"')):
            path = binaries / name
            path.write_text('#!/bin/sh\n' + body + '\n')
            path.chmod(0o755)
        result = subprocess.run(['/bin/sh', '-c', generated[0]], capture_output=True, text=True,
                                env=dict(os.environ, PATH=str(binaries), BOOTSTRAP_MARKER=str(marker)))
        self.assertEqual(result.returncode, 2)
        self.assertIn('Run provisioning as a normal user', result.stderr)
        self.assertFalse(marker.exists())
