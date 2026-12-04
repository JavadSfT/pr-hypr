"""Interactive package installation for the local installer and SSH target."""
import base64
from contextlib import contextmanager
import json
import os
import re
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time


def checked_run(args, **options):
    return subprocess.run(args, check=True, **options)


@contextmanager
def sudo_session(run=checked_run, authenticated=False):
    """Keep the current TTY's sudo ticket alive; never read a password."""
    run(['sudo', '-n', '-v'] if authenticated else ['sudo', '-v'])
    stopped = threading.Event()
    def refresh():
        while not stopped.wait(30):
            try:
                run(['sudo', '-n', '-v'], stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            except (OSError, subprocess.SubprocessError):
                break
    keeper = None
    if not authenticated:
        keeper = threading.Thread(target=refresh, daemon=True)
        keeper.start()
    try:
        yield
    finally:
        stopped.set()
        if keeper is not None:
            keeper.join(timeout=6)
        # Revoke this transaction's ticket; do not retain authorization in watch.
        try:
            run(['sudo', '-k'], stdin=subprocess.DEVNULL, timeout=5)
        except (OSError, subprocess.SubprocessError):
            print('WARNING: sudo ticket cleanup failed; run sudo -k from this terminal.', file=sys.stderr)


def build_and_install(directory, run, package):
    """Install the primary and produced debug archive without makepkg's sudo -k."""
    run(['makepkg'], cwd=directory, timeout=None)
    listing = run(['makepkg', '--packagelist'], cwd=directory, stdout=subprocess.PIPE).stdout
    if isinstance(listing, bytes):
        listing = listing.decode('utf-8')
    artifacts, primary = [], False
    for line in listing.splitlines():
        if not line:
            continue
        path = Path(line)
        if not path.is_absolute():
            path = directory.absolute() / path
        fields = path.name.rsplit('-', 3)
        name = fields[0] if len(fields) == 4 else ''
        if name not in (package, package + '-debug') or path.is_symlink():
            raise ValueError(f'Invalid makepkg package list entry: {path.name}')
        # makepkg predicts a debug archive even when no debug symbols exist.
        if name == package + '-debug' and not path.exists():
            print(f'Skipping unbuilt optional debug package: {path.name}', flush=True)
            continue
        if not path.is_file():
            raise ValueError(f'makepkg did not produce a regular package artifact: {path.name}; installation aborted')
        artifacts.append(path)
        primary = primary or name == package
    if not primary:
        raise ValueError(f'makepkg did not produce the required package artifact: {package}; installation aborted')
    run(['sudo', '-n', 'pacman', '-U', '--needed', '--noconfirm', '--', *map(str, artifacts)], timeout=None)


def install_helper(name, run, assume_yes=False):
    package = name + '-bin'
    with tempfile.TemporaryDirectory(prefix='pr-hypr-aur-') as name:
        directory = Path(name) / package
        run(['git', 'clone', '--depth=1', f'https://aur.archlinux.org/{package}.git', str(directory)])
        files = [str(file) for file in sorted(directory.iterdir()) if file.is_file() and not file.name.startswith('.')]
        if not assume_yes:
            run(['less', *files])
            if input(f'Build and install the reviewed {package} package? [y/N] ').strip().lower() not in ('y', 'yes'):
                raise ValueError(f'{package} installation was declined')
        if assume_yes:
            build_and_install(directory, run, package)
        else:
            run(['makepkg', '--syncdeps', '--install'], cwd=directory)


def install_packages(official, aur, helper, system_ui=None, run=checked_run, *, ensure_only=False, assume_yes=False):
    confirmation = ['--noconfirm'] if assume_yes else []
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
        run(['sudo', *(['-n'] if assume_yes else []), 'pacman', '-Syu', '--needed', *confirmation, *official], timeout=None)
    if aur:
        if not shutil.which(helper):
            install_helper(helper, run, assume_yes)
        review = []
        if assume_yes:
            print('Automatic confirmation enabled, including third-party AUR builds.', file=sys.stderr)
            review = ['--sudoflags=-n'] + (['--answerclean', 'None', '--answerdiff', 'None', '--answeredit', 'None']
                                         if helper == 'yay' else ['--skipreview'])
        else:
            print('Review each PKGBUILD in the helper prompts. AUR definitions are third-party code.', file=sys.stderr)
        run([helper, '-S', '--needed', *confirmation, *review, *aur], timeout=None)
    if system_ui:
        with tempfile.TemporaryDirectory(prefix='pr-hypr-system-ui-') as name:
            directory = Path(name)
            for filename in ('PKGBUILD', 'greetd.toml', 'greetd.service.conf', 'pr-hypr-void.plymouth', 'watermark.png',
                             'greeter.sh', 'session.sh', 'pr-hypr-login-check.service', 'pr-hypr-login-check.timer', 'activate.py'):
                (directory / filename).write_bytes(base64.b64decode(system_ui[filename], validate=True))
            if ensure_only and 'pr-hypr-void-system-ui' in installed:
                current = run(['pacman', '-Q', 'pr-hypr-void-system-ui'], capture_output=True, text=True).stdout.split()[-1]
                version = next(line.removeprefix('pkgver=') for line in (directory / 'PKGBUILD').read_text().splitlines() if line.startswith('pkgver='))
                if current == version + '-1':
                    return
            if assume_yes:
                build_and_install(directory, run, 'pr-hypr-void-system-ui')
            else:
                run(['makepkg', '--install'], cwd=directory, timeout=None)


def provision(request, run=checked_run):
    token = request.pop('startup_token', None)
    authenticated = request.pop('sudo_authenticated', False)
    if token is not None and not re.fullmatch(r'[a-f0-9]{32}', token):
        raise ValueError('Invalid development startup token')
    with sudo_session(run, authenticated=authenticated):
        install_packages(**request, run=run)
        if token is None:
            return
        # Keep this SSH TTY and its sudo ticket through host-side managed sync.
        with tempfile.TemporaryDirectory(prefix='pr-hypr-startup-', dir='/tmp') as name:
            print(f'\nPR_HYPR_READY:{token}:{name}', flush=True)
            ready = Path(name) / 'continue'
            deadline = time.monotonic() + 600
            while not ready.exists():
                if time.monotonic() >= deadline:
                    raise ValueError('Timed out waiting for managed sync; system UI activation skipped')
                time.sleep(0.2)
            if ready.is_symlink() or ready.read_text() != token:
                raise ValueError('Invalid startup continuation; system UI activation skipped')
            run(['sudo', '-n', '--', '/usr/bin/python3', '-I', '/usr/lib/pr-hypr/activate.py'], timeout=None)


if __name__ == '__main__':
    for interrupted in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(interrupted, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        if os.getuid() == 0:
            raise ValueError('Run provisioning as a normal user')
        if 'ID=arch' not in Path('/etc/os-release').read_text().splitlines():
            raise ValueError('Target provisioning supports Arch Linux only')
        if not sys.stdin.isatty():
            raise ValueError('Package provisioning requires an interactive SSH terminal')
        provision(json.loads(sys.argv[1]))
    except (ValueError, EOFError, OSError, subprocess.SubprocessError, KeyboardInterrupt) as error:
        print(f'Package provisioning failed: {error}', file=sys.stderr)
        sys.exit(2)
