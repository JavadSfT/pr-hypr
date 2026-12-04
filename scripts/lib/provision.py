"""Interactive package installation for the local installer and SSH target."""
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def checked_run(args, **options):
    return subprocess.run(args, check=True, **options)


def install_helper(name, run):
    package = name + '-bin'
    with tempfile.TemporaryDirectory(prefix='pr-hypr-aur-') as name:
        directory = Path(name) / package
        run(['git', 'clone', '--depth=1', f'https://aur.archlinux.org/{package}.git', str(directory)])
        files = [str(file) for file in sorted(directory.iterdir()) if file.is_file() and not file.name.startswith('.')]
        run(['less', *files])
        if input(f'Build and install the reviewed {package} package? [y/N] ').strip().lower() not in ('y', 'yes'):
            raise ValueError(f'{package} installation was declined')
        run(['makepkg', '--syncdeps', '--install'], cwd=directory)


def install_packages(official, aur, helper, system_ui=None, run=checked_run, *, ensure_only=False):
    installed = set()
    if ensure_only:
        installed = set(run(['pacman', '-Qq'], capture_output=True, text=True).stdout.splitlines())
        aur = [package for package in aur if package not in installed]
        if aur and helper is None:
            helper = next((name for name in ('paru', 'yay') if shutil.which(name)), 'yay')
    if aur and (helper not in ('yay', 'paru') or (not ensure_only and not shutil.which(helper))):
        raise ValueError('Select an installed helper with --aur-helper yay|paru; see docs/installation.md')
    if not ensure_only or set(official) - installed:
        if not ensure_only:
            run(['pacman', '-Si', *official], stdout=subprocess.DEVNULL)
        run(['sudo', 'pacman', '-Syu', '--needed', *official], timeout=None)
    if aur:
        if not shutil.which(helper):
            install_helper(helper, run)
        print('Review each PKGBUILD in the helper prompts. AUR definitions are third-party code.', file=sys.stderr)
        run([helper, '-S', '--needed', *aur], timeout=None)
    if system_ui:
        with tempfile.TemporaryDirectory(prefix='pr-hypr-system-ui-') as name:
            directory = Path(name)
            for filename in ('PKGBUILD', 'greetd.toml', 'greetd.service.conf', 'pr-hypr-void.plymouth', 'watermark.png', 'greeter.sh', 'session.sh', 'pr-hypr-login-check.service', 'pr-hypr-login-check.timer', 'activate.py'):
                (directory / filename).write_bytes(base64.b64decode(system_ui[filename], validate=True))
            if ensure_only and 'pr-hypr-void-system-ui' in installed:
                current = run(['pacman', '-Q', 'pr-hypr-void-system-ui'], capture_output=True, text=True).stdout.split()[-1]
                version = next(line.removeprefix('pkgver=') for line in (directory / 'PKGBUILD').read_text().splitlines() if line.startswith('pkgver='))
                if current == version + '-1':
                    return
            run(['makepkg', '--install'], cwd=directory, timeout=None)


if __name__ == '__main__':
    try:
        if os.getuid() == 0:
            raise ValueError('Run provisioning as a normal user')
        if 'ID=arch' not in Path('/etc/os-release').read_text().splitlines():
            raise ValueError('Target provisioning supports Arch Linux only')
        if not sys.stdin.isatty():
            raise ValueError('Package provisioning requires an interactive SSH terminal')
        install_packages(**json.loads(sys.argv[1]))
    except (ValueError, EOFError, OSError, subprocess.SubprocessError) as error:
        print(f'Package provisioning failed: {error}', file=sys.stderr)
        sys.exit(2)
