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

    def test_missing_build_artifact_aborts_before_privileged_install(self):
        def missing(args, **options):
            self.operations.append(list(args))
            return SimpleNamespace(stdout='/missing/pr-hypr-void-system-ui-1-1-any.pkg.tar.zst\n')
        with tempfile.TemporaryDirectory() as name:
            with self.assertRaisesRegex(ValueError, 'did not produce'):
                p.build_and_install(Path(name), missing)
        self.assertFalse(any(args[0] == 'sudo' for args in self.operations))


if __name__ == '__main__':
    unittest.main()
