"""Package flags and one-TTY startup, with all privileged commands mocked."""
import base64
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from scripts.lib import provision as p


class ProvisionTests(unittest.TestCase):
    def setUp(self):
        self.operations = []

    def fake_run(self, args, **options):
        self.operations.append(list(args))
        if args == ['makepkg']:
            (options['cwd'] / 'pr-hypr-void-system-ui-1-1-any.pkg.tar.zst').write_bytes(b'isolated archive fixture')
        if args == ['makepkg', '--packagelist']:
            return SimpleNamespace(stdout=(str(options['cwd'] / 'pr-hypr-void-system-ui-1-1-any.pkg.tar.zst') + '\n').encode())
        return SimpleNamespace(stdout='')

    def test_auto_confirmation_covers_pacman_aur_and_local_package(self):
        names = ('PKGBUILD', 'greetd.toml', 'greetd.service.conf', 'pr-hypr-void.plymouth', 'watermark.png',
                 'greeter.sh', 'session.sh', 'pr-hypr-login-check.service', 'pr-hypr-login-check.timer', 'activate.py')
        bundle = {name: base64.b64encode(b'fixture').decode() for name in names}
        with patch.object(p.shutil, 'which', return_value='/usr/bin/yay'):
            p.install_packages(['python'], ['spotify'], 'yay', bundle, run=self.fake_run, assume_yes=True)
        official = next(args for args in self.operations if 'pacman' in args and '-Syu' in args)
        self.assertEqual(official[:4], ['sudo', '-n', 'pacman', '-Syu'])
        self.assertIn('--noconfirm', official)
        aur = next(args for args in self.operations if args[0] == 'yay')
        self.assertIn('--noconfirm', aur)
        self.assertIn('--answerdiff', aur)
        build = next(args for args in self.operations if args[0] == 'makepkg')
        self.assertNotIn('--install', build)
        self.assertNotIn('--syncdeps', build)
        package = next(args for args in self.operations if '-U' in args)
        self.assertEqual(package[:4], ['sudo', '-n', 'pacman', '-U'])
        self.assertIn('--noconfirm', package)

    def test_paru_auto_mode_skips_review_without_running_as_root(self):
        with patch.object(p.shutil, 'which', return_value='/usr/bin/paru'):
            p.install_packages([], ['spotify'], 'paru', run=self.fake_run, assume_yes=True)
        aur = next(args for args in self.operations if args[0] == 'paru')
        self.assertIn('--skipreview', aur)
        self.assertIn('--noconfirm', aur)

    def test_default_installer_keeps_interactive_confirmation(self):
        p.install_packages(['python'], [], None, run=self.fake_run)
        self.assertFalse(any('--noconfirm' in args for args in self.operations))

    def test_startup_authenticates_once_and_activates_only_after_sync(self):
        token = 'a' * 32
        def console(message, **options):
            if 'PR_HYPR_READY:' in str(message):
                _, supplied, directory = message.strip().split(':')
                self.assertEqual(supplied, token)
                self.operations.append(['managed-sync'])
                (Path(directory) / 'continue').write_text(token)
        with patch('builtins.print', side_effect=console):
            p.provision(dict(official=[], aur=[], helper=None, ensure_only=True,
                             assume_yes=True, startup_token=token), run=self.fake_run)
        self.assertEqual(self.operations.count(['sudo', '-v']), 1)
        sync = self.operations.index(['managed-sync'])
        activation = next(i for i, args in enumerate(self.operations) if '/usr/lib/pr-hypr/activate.py' in args)
        self.assertLess(sync, activation)
        self.assertEqual(self.operations[activation][:3], ['sudo', '-n', '--'])
        self.assertEqual(self.operations[-1], ['sudo', '-k'])
        self.assertFalse(any('-S' in args for args in self.operations if args[0] == 'sudo'))

    def test_failed_sync_closes_authorization_without_activation(self):
        def console(message, **options):
            if 'PR_HYPR_READY:' in str(message):
                raise ValueError('managed sync failed')
        with patch('builtins.print', side_effect=console):
            with self.assertRaisesRegex(ValueError, 'managed sync failed'):
                p.provision(dict(official=[], aur=[], helper=None, ensure_only=True,
                                 startup_token='b' * 32), run=self.fake_run)
        self.assertFalse(any('/usr/lib/pr-hypr/activate.py' in args for args in self.operations))
        self.assertEqual(self.operations[-1], ['sudo', '-k'])

    def test_invalid_startup_token_fails_before_sudo(self):
        with self.assertRaisesRegex(ValueError, 'Invalid development startup token'):
            p.provision({'startup_token': '../bad'}, run=self.fake_run)
        self.assertEqual(self.operations, [])

    def test_inherited_sudo_ticket_never_falls_back_to_password_prompt(self):
        with p.sudo_session(self.fake_run, authenticated=True):
            self.operations.append(['work'])
        self.assertEqual(self.operations[0], ['sudo', '-n', '-v'])
        self.assertNotIn(['sudo', '-v'], self.operations)
        self.assertEqual(self.operations[-1], ['sudo', '-k'])

    def test_missing_build_artifact_aborts_before_privileged_install(self):
        def missing(args, **options):
            self.operations.append(list(args))
            return SimpleNamespace(stdout='/missing/pr-hypr-void-system-ui-1-1-any.pkg.tar.zst\n')
        with tempfile.TemporaryDirectory() as name:
            with self.assertRaisesRegex(ValueError, 'did not produce'):
                p.build_and_install(Path(name), missing, 'pr-hypr-void-system-ui')
        self.assertFalse(any(args[0] == 'sudo' for args in self.operations))

    def test_unbuilt_optional_debug_package_does_not_block_installation(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            archive = directory / 'pr-hypr-void-system-ui-1.abc-1-any.pkg.tar.zst'
            debug = directory / 'pr-hypr-void-system-ui-debug-1.abc-1-any.pkg.tar.zst'
            def build(args, **options):
                self.operations.append(list(args))
                if args == ['makepkg']:
                    archive.write_bytes(b'isolated archive')
                return SimpleNamespace(stdout=f'{archive}\n{debug}\n'.encode())
            failure = None
            try:
                p.build_and_install(directory, build, 'pr-hypr-void-system-ui')
            except ValueError as error:
                failure = str(error)
            self.assertIsNone(failure, f'An unbuilt optional debug package blocked installation: {failure}')
            install = next(args for args in self.operations if args[0] == 'sudo')
            self.assertIn(str(archive), install)
            self.assertNotIn(str(debug), install)

    def test_relative_package_list_paths_are_relative_to_build_directory(self):
        with tempfile.TemporaryDirectory(prefix='package build ') as name:
            directory = Path(name)
            archive = directory / 'fixture-1-1-any.pkg.tar.zst'
            def build(args, **options):
                self.operations.append(list(args))
                if args == ['makepkg']:
                    archive.write_bytes(b'isolated archive')
                return SimpleNamespace(stdout=b'./fixture-1-1-any.pkg.tar.zst\n')
            p.build_and_install(directory, build, 'fixture')
            install = next(args for args in self.operations if args[0] == 'sudo')
            self.assertEqual(install[-1], str(archive))

    def test_existing_debug_archive_is_installed_with_primary_package(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            archives = [directory / filename for filename in
                        ('fixture-1-1-any.pkg.tar.zst', 'fixture-debug-1-1-any.pkg.tar.zst')]
            def build(args, **options):
                self.operations.append(list(args))
                if args == ['makepkg']:
                    for archive in archives:
                        archive.write_bytes(b'isolated archive')
                return SimpleNamespace(stdout='\n'.join(map(str, archives)))
            p.build_and_install(directory, build, 'fixture')
            install = next(args for args in self.operations if args[0] == 'sudo')
            self.assertEqual(install[-2:], list(map(str, archives)))

    def test_missing_primary_is_not_hidden_by_existing_debug_archive(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            archive = directory / 'fixture-1-1-any.pkg.tar.zst'
            debug = directory / 'fixture-debug-1-1-any.pkg.tar.zst'
            def build(args, **options):
                self.operations.append(list(args))
                if args == ['makepkg']:
                    debug.write_bytes(b'isolated debug archive')
                return SimpleNamespace(stdout=f'{archive}\n{debug}\n')
            with self.assertRaisesRegex(ValueError, 'did not produce'):
                p.build_and_install(directory, build, 'fixture')
            self.assertFalse(any(args[0] == 'sudo' for args in self.operations))

    def test_package_symlink_and_unexpected_package_are_rejected(self):
        for filename, symlink in (('fixture-1-1-any.pkg.tar.zst', True),
                                  ('unrelated-1-1-any.pkg.tar.zst', False)):
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as name:
                directory = Path(name)
                archive = directory / filename
                def build(args, **options):
                    self.operations.append(list(args))
                    if args == ['makepkg']:
                        if symlink:
                            payload = directory / 'payload'
                            payload.write_bytes(b'isolated archive')
                            archive.symlink_to(payload)
                        else:
                            archive.write_bytes(b'isolated archive')
                    return SimpleNamespace(stdout=str(archive))
                self.operations.clear()
                with self.assertRaisesRegex(ValueError, 'Invalid makepkg'):
                    p.build_and_install(directory, build, 'fixture')
                self.assertFalse(any(args[0] == 'sudo' for args in self.operations))


if __name__ == '__main__':
    unittest.main()
