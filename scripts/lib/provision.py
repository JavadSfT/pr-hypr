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


def install_packages(official, aur, helper, system_ui=None, run=checked_run):
    if aur and (helper not in ('yay', 'paru') or not shutil.which(helper)):
        raise ValueError('Select an installed helper with --aur-helper yay|paru; see docs/installation.md')
    run(['pacman', '-Si', *official], stdout=subprocess.DEVNULL)
    run(['sudo', 'pacman', '-Syu', '--needed', *official], timeout=None)
    if aur:
        print('Review each PKGBUILD in the helper prompts. AUR definitions are third-party code.', file=sys.stderr)
        run([helper, '-S', '--needed', *aur], timeout=None)
    if system_ui:
        with tempfile.TemporaryDirectory(prefix='pr-hypr-system-ui-') as name:
            directory = Path(name)
            for filename in ('PKGBUILD', 'greetd.toml', 'greetd.service.conf', 'pr-hypr-void.plymouth', 'watermark.png'):
                (directory / filename).write_bytes(base64.b64decode(system_ui[filename], validate=True))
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
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f'Package provisioning failed: {error}', file=sys.stderr)
        sys.exit(2)
