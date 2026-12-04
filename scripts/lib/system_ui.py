"""Activate the installed VOID system UI on standard Arch boot layouts."""
import argparse
import configparser
from dataclasses import dataclass
import fcntl
import hashlib
import json
import os
import pwd
from pathlib import Path
import re
import shlex
import shutil
import signal
import struct
import subprocess
import tempfile
import time
from datetime import datetime, timezone


THEME = 'pr-hypr-void'
MKINIT = Path('/etc/mkinitcpio.conf')
PLYMOUTH = Path('/etc/plymouth/plymouthd.conf')
KERNEL_CMDLINE = Path('/etc/kernel/cmdline')
GRUB_DEFAULT = Path('/etc/default/grub')
GRUB_CONFIG = Path('/boot/grub/grub.cfg')
ALIAS = Path('/etc/systemd/system/display-manager.service')
DEFAULT = Path('/etc/systemd/system/default.target')
GREETER = Path('/etc/greetd/pr-hypr.toml')
UNIT = Path('/etc/systemd/system/greetd.service.d/80-pr-hypr.conf')
DATA = Path('/usr/share/pr-hypr/system-ui')
STATE = Path('/var/lib/pr-hypr/system-ui')
GREETER_SCRIPT = Path('/etc/greetd/pr-hypr-greeter.sh')
SESSION_SCRIPT = Path('/etc/greetd/pr-hypr-session.sh')
CHECK_UNIT = Path('/etc/systemd/system/pr-hypr-login-check.service')
CHECK_TIMER = Path('/etc/systemd/system/pr-hypr-login-check.timer')
CHECK_LINK = Path('/etc/systemd/system/timers.target.wants/pr-hypr-login-check.timer')
MANAGED = (GREETER, UNIT, GREETER_SCRIPT, SESSION_SCRIPT, CHECK_UNIT, CHECK_TIMER)
FILENAMES = ('greetd.toml', 'greetd.service.conf', 'greeter.sh', 'session.sh',
             'pr-hypr-login-check.service', 'pr-hypr-login-check.timer')
RECOVERY = 'sudo /usr/bin/python3 -I /usr/lib/pr-hypr/activate.py'
LOG_READY = False


def require(condition, message):
    if not condition:
        raise ValueError(message)


def run(*arguments, include_stderr=False):
    result = subprocess.run(arguments, text=True, capture_output=True, timeout=120)
    if result.returncode:
        # Do not log arbitrary stdout or environment (greetings are user data).
        event(f'Command failed: {arguments[0]} exit={result.returncode}; inspect the service journal for details')
        raise subprocess.CalledProcessError(result.returncode, arguments[0])
    return result.stdout + result.stderr if include_stderr else result.stdout


def event(message):
    line = datetime.now(timezone.utc).isoformat() + ' ' + message
    try:
        print(line, flush=True)
    except BrokenPipeError:
        pass  # An SSH disconnect must not interrupt file recovery.
    if LOG_READY:
        try:
            fd = os.open(STATE / 'activation.log', os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'w') as stream:
                stream.write(line + '\n')
                stream.flush()
                os.fsync(stream.fileno())
        except OSError:
            try:
                print('WARNING: activation log could not be persisted; inspect the system journal. Recovery will continue.', flush=True)
            except BrokenPipeError:
                pass



def unit_status(action, unit):
    result = subprocess.run(['systemctl', action, unit], capture_output=True, text=True)
    return result.stdout.strip()


def bluetooth_available():
    return any(Path('/sys/class/bluetooth').glob('hci[0-9]*'))


def service_changes():
    changes = []
    network = 'NetworkManager.service'
    if unit_status('is-enabled', network) == 'disabled':
        alternatives = ('systemd-networkd.service', 'dhcpcd.service', 'connman.service',
                        'netctl.service', 'iwd.service')
        competing = any(unit_status('is-active', unit) in ('active', 'activating')
                        or unit_status('is-enabled', unit) in ('enabled', 'enabled-runtime')
                        for unit in alternatives)
        if competing:
            print('Keeping the guest’s existing network service.', flush=True)
        else:
            # Starting a new network manager over SSH can disconnect provisioning.
            changes.append((network, True, False))
    bluetooth = 'bluetooth.service'
    status = unit_status('is-enabled', bluetooth)
    enable = status == 'disabled'
    start = (status in ('disabled', 'enabled', 'enabled-runtime') and bluetooth_available()
             and unit_status('is-active', bluetooth) == 'inactive')
    if enable or start:
        changes.append((bluetooth, enable, start))
    return changes

def update_hooks(text):
    matches = list(re.finditer(r'^([ \t]*HOOKS[ \t]*=[ \t]*)\(([^()]*)\)([ \t]*(?:#.*)?)$', text, re.M))
    require(len(matches) == 1, 'Expected one plain HOOKS array in mkinitcpio.conf')
    match = matches[0]
    require(re.fullmatch(r'[A-Za-z0-9_\s-]+', match[2]), 'Unsupported mkinitcpio HOOKS syntax')
    hooks = match[2].split()
    require(len(set(hooks)) == len(hooks) and not {'plymouth-encrypt', 'sd-plymouth'} & set(hooks),
            'Unsupported or duplicate Plymouth hooks')
    if 'plymouth' in hooks:
        hooks.remove('plymouth')
    earliest = hooks.index('systemd') + 1 if 'systemd' in hooks else 0
    before = min((hooks.index(hook) for hook in ('encrypt', 'sd-encrypt', 'filesystems') if hook in hooks), default=len(hooks))
    require(before >= earliest, 'The systemd hook must precede the disk unlock hook')
    hooks.insert(before, 'plymouth')
    if hooks == match[2].split():
        return text
    return text[:match.start()] + match[1] + '(' + ' '.join(hooks) + ')' + match[3] + text[match.end():]


def update_options(text, pattern, label):
    matches = list(re.finditer(pattern, text, re.M))
    require(len(matches) == 1, f'Expected one simple options line in {label}')
    match = matches[0]
    options = match['options']
    require(not any(char in options for char in '$`\\'), f'Unsupported options expansion in {label}')
    words = shlex.split(options)
    require('nosplash' not in words and 'plymouth.enable=0' not in words and 'rd.plymouth=0' not in words,
            f'{label} explicitly disables Plymouth')
    if 'splash' in words:
        return text
    return text[:match.start('options')] + (options + ' splash').strip() + text[match.end('options'):]


def current_loader():
    variables = list(Path('/sys/firmware/efi/efivars').glob('LoaderInfo-*'))
    if len(variables) == 1:
        return variables[0].read_bytes()[4:].decode('utf-16-le').strip('\0')
    return ''



def uki_command_line(path):
    """Read the embedded options from an unsigned, unmeasured PE image."""
    def read_at(stream, offset, length):
        stream.seek(offset)
        data = stream.read(length)
        require(len(data) == length, 'Truncated unified kernel image')
        return data

    with path.open('rb') as stream:
        dos = read_at(stream, 0, 64)
        require(dos[:2] == b'MZ', 'Invalid unified kernel image header')
        offset = struct.unpack_from('<I', dos, 60)[0]
        header = read_at(stream, offset, 24)
        require(header[:4] == b'PE\x00\x00', 'Invalid unified kernel image signature')
        count = struct.unpack_from('<H', header, 6)[0]
        size = struct.unpack_from('<H', header, 20)[0]
        opt = read_at(stream, offset + 24, size)
        require(0 < count <= 96 and len(opt) >= 152, 'Unsupported unified kernel image layout')
        magic = struct.unpack_from('<H', opt)[0]
        require(magic in (0x10b, 0x20b), 'Unsupported unified kernel image format')
        security = 144 if magic == 0x20b else 128
        require(struct.unpack_from('<II', opt, security) == (0, 0), 'Signed unified kernel image')
        sections = {}
        for index in range(count):
            section = read_at(stream, offset + 24 + size + 40 * index, 40)
            name = section[:8].rstrip(b'\x00')
            sections[name] = struct.unpack_from('<II', section, 16)
        require(not {b'.pcrsig', b'.pcrpkey'} & sections.keys(), 'Measured UKI signing policy detected')
        require({b'.linux', b'.initrd', b'.cmdline'} <= sections.keys(), 'UKI is missing required sections')
        length, start = sections[b'.cmdline']
        require(0 < length <= 65536, 'Unsupported embedded kernel command line size')
        return read_at(stream, start, length).rstrip(b'\x00').decode().strip()


def uki_options(source, embedded):
    words = shlex.split(source)
    require(not any('tpm2' in word.lower() for word in words), 'TPM-bound disk unlock may depend on the UKI')
    plain = [word for word in words if word != 'splash']
    require(plain and all(not any('tpm2' in word.lower() for word in shlex.split(line))
                         and [word for word in shlex.split(line) if word != 'splash'] == plain
                         for line in embedded),
            'Existing UKI arguments differ from the mkinitcpio command line')
    return update_options(source, r'^(?P<options>[^\r\n]+)$', 'UKI kernel command line')


def plan_uki(ukis):
    secure_boot = list(Path('/sys/firmware/efi/efivars').glob('SecureBoot-*'))
    if len(secure_boot) == 1:
        disabled = secure_boot[0].read_bytes()[4:] == b'\x00'
    else:
        disabled = bool(re.search(r'^\s*Secure Boot:\s+disabled\b', run('bootctl', 'status'), re.M))
    require(disabled, 'Cannot verify that Secure Boot is disabled for UKI regeneration')
    for path in (Path('/etc/crypttab'), Path('/etc/crypttab.initramfs')):
        if path.is_file():
            require(not any('tpm2-device' in line.split('#', 1)[0] for line in path.read_text().splitlines()),
                    'TPM-bound disk unlock may depend on the UKI')
    for path in ukis:
        safe(path)
        run('findmnt', '--mountpoint', str(path.parents[2]), '--noheadings')
    safe(KERNEL_CMDLINE)
    embedded = [uki_command_line(path) for path in sorted(ukis)]
    source = KERNEL_CMDLINE.read_text() if KERNEL_CMDLINE.is_file() else embedded[0] + '\n'
    return KERNEL_CMDLINE, uki_options(source, embedded)


def supported_preset_options(value):
    arguments = iter(shlex.split(value))
    for argument in arguments:
        option = next(arguments, '')
        if argument in ('-S', '--skiphooks') and option == 'autodetect':
            continue
        if argument == '--splash' and re.fullmatch(r'/usr/share/[\w./-]+\.bmp', option):
            continue
        if argument == '--cmdline' and option == str(KERNEL_CMDLINE):
            continue
        return False
    return True



def boot_plan():
    require(shutil.which('mkinitcpio') and shutil.which('lsinitcpio'), 'Automatic splash setup requires mkinitcpio and lsinitcpio')
    for mount in ('/boot', '/efi', '/boot/efi'):
        lookup = subprocess.run(['findmnt', '--fstab', '--mountpoint', mount], capture_output=True)
        if lookup.returncode == 0:
            run('findmnt', '--mountpoint', mount, '--noheadings')
    for override in Path('/etc/mkinitcpio.conf.d').glob('*.conf'):
        require(not re.search(r'^\s*HOOKS\b', override.read_text(), re.M),
                'A mkinitcpio drop-in overrides HOOKS')
    images, ukis = set(), set()
    presets = sorted(Path('/etc/mkinitcpio.d').glob('*.preset'))
    require(presets, 'No mkinitcpio presets found')
    for preset in presets:
        text = preset.read_text()
        for line in text.splitlines():
            if line.strip().startswith('#') or not line.strip():
                continue
            field, sep, value = line.partition('=')
            require(sep and re.fullmatch(r'\s*\w+\s*', field), 'Unrecognized mkinitcpio preset syntax')
            field = field.strip()
            if field == 'PRESETS':
                require(re.fullmatch(r'\s*\([\w\s\x27"-]+\)\s*', value), 'Unsupported mkinitcpio preset list')
                continue
            values = shlex.split(value, comments=True)
            require(len(values) == 1 and not any(char in values[0] for char in '$`\\'),
                    'Unsupported mkinitcpio preset value')
            if field.endswith('_image') and not field.endswith('_efi_image'):
                image = Path(values[0])
                require(re.fullmatch(r'/boot/initramfs-[\w.-]+\.img', str(image)),
                        'Unsupported mkinitcpio image destination')
                images.add(image)
            elif field.endswith('_uki') or field.endswith('_efi_image'):
                path = Path(values[0])
                require(re.fullmatch(r'/(?:boot|efi|boot/efi)/EFI/Linux/[\w.-]+\.efi', str(path)),
                        'Unsupported unified kernel image destination')
                ukis.add(path)
            elif field.endswith('_cmdline'):
                require(values[0] == str(KERNEL_CMDLINE), 'Custom UKI command line source is unsupported')
            elif field.endswith('_splash'):
                require(re.fullmatch(r'/usr/share/[\w./-]+\.bmp', values[0]), 'Unsupported UKI splash source')
            elif field.endswith('_config'):
                require(values[0] == str(MKINIT), 'Custom mkinitcpio configuration is unsupported')
            elif field.endswith('_options'):
                require(supported_preset_options(values[0]),
                        'Custom mkinitcpio preset options are unsupported')
            else:
                require(field.endswith('_kver'), 'Unrecognized mkinitcpio preset field')
    require(images or ukis, 'No supported mkinitcpio output was found')
    require(all(image.is_file() for image in images | ukis), 'Expected existing mkinitcpio output files')
    if ukis:
        entry, options = plan_uki(ukis)
        return entry, options, sorted(images | ukis), False

    cmdline = Path('/proc/cmdline').read_text()
    if current_loader().startswith('systemd-boot '):
        entries = json.loads(run('bootctl', 'list', '--json=short'))
        defaults = [entry for entry in entries if entry.get('isDefault') is True]
        require(len(defaults) == 1 and defaults[0].get('type') == 'type1',
                'Automatic splash setup requires a default systemd-boot Type #1 entry')
        entry = Path(defaults[0]['path'])
        require(re.fullmatch(r'/(?:boot|efi|boot/efi)/loader/entries/[\w.-]+\.conf', str(entry)),
                'Unexpected systemd-boot entry path')
        boot = entry.parents[2]
        run('findmnt', '--mountpoint', str(boot), '--noheadings')
        source = entry.read_text()
        initrds = {boot / match.lstrip('/') for match in re.findall(r'^\s*initrd\s+(/[^\s]+)\s*$', source, re.M)}
        require(bool(initrds & images), 'Default boot entry does not reference a supported mkinitcpio image')
        options = update_options(source, r'^[ \t]*options[ \t]+(?P<options>[^\r\n]+)$', 'systemd-boot entry')
        return entry, options, sorted(images), False

    require('BOOT_IMAGE=' in cmdline and GRUB_CONFIG.is_file() and GRUB_DEFAULT.is_file(),
            'Could not identify a supported GRUB or systemd-boot layout')
    require(shutil.which('grub-mkconfig') and shutil.which('grub-script-check'), 'GRUB validation tools are missing')
    source = GRUB_DEFAULT.read_text()
    assignment = r"^[ \t]*GRUB_CMDLINE_LINUX_DEFAULT=(?P<quote>[\x27\x22])(?P<options>[^\x27\x22\r\n]*)(?P=quote)[ \t]*(?:#.*)?$"
    options = update_options(source, assignment, 'GRUB defaults')
    require(any(image.name in GRUB_CONFIG.read_text() for image in images),
            'GRUB does not reference a supported mkinitcpio image')
    return GRUB_DEFAULT, options, sorted(images), True


def verify_grub(previous, candidate):
    title = rb"""^[ \t]*menuentry[ \t]+(['"])([^\r\n]+?)\1"""
    old_entries = {match[1] for match in re.findall(title, previous, re.M)}
    new_entries = {match[1] for match in re.findall(title, candidate, re.M)}
    require(old_entries and old_entries <= new_entries, 'Generated GRUB menu would lose existing entries')
    require(re.search(rb'^[ \t]*linux(?:efi)?[ \t]+[^\r\n]*[ \t]splash(?:[ \t]|$)', candidate, re.M),
            'Generated GRUB menu did not enable the splash')


def atomic(path, data, mode=0o644, owner=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.pr-hypr-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            if isinstance(data, Path):
                with data.open('rb') as source:
                    shutil.copyfileobj(source, stream)
            else:
                stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if owner is not None:
            os.chown(name, *owner)
        os.chmod(name, mode)
        os.replace(name, path)
        fd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        Path(name).unlink(missing_ok=True)


def safe(path):
    require(path.is_absolute() and '..' not in path.parts and not any(parent.is_symlink() for parent in path.parents),
            f'Unsafe system path: {path}')
    if path == CHECK_LINK and path.is_symlink():
        require(os.readlink(path) == str(CHECK_TIMER), 'Unexpected login check timer link')
    elif path in (ALIAS, DEFAULT) and path.is_symlink():
        require(path.resolve().parent == Path('/usr/lib/systemd/system'), 'Unexpected display manager alias')
    else:
        require(not path.is_symlink() and (not path.exists() or path.is_file()), f'Unexpected system path: {path}')


def file_hash(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def backup(paths, services=()):
    directory = Path(tempfile.mkdtemp(prefix='backup-', dir=STATE))
    for path in paths:
        safe(path)
    metadata = {}
    for index, path in enumerate(paths):
        if path.exists() or path.is_symlink():
            saved = directory / str(index)
            shutil.copy2(path, saved, follow_symlinks=False)
            if not saved.is_symlink():
                info = path.stat()
                metadata[str(index)] = [info.st_uid, info.st_gid, info.st_mode & 0o7777,
                                        file_hash(saved)]
                with saved.open('rb') as stream:
                    os.fsync(stream.fileno())
    atomic(directory / 'paths.json', json.dumps([str(path) for path in paths]).encode(), 0o600)
    atomic(directory / 'services.json', json.dumps(services).encode(), 0o600)
    atomic(directory / 'ownership.json', json.dumps(metadata).encode(), 0o600)
    atomic(STATE / 'pending', directory.name.encode(), 0o600)
    return directory


def set_unit_link(path, target):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.pr-hypr-', dir=path.parent) as name:
        link = Path(name) / path.name
        link.symlink_to(target)
        os.replace(link, path)
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def restore(directory, only=None):
    event('Rollback from ' + str(directory))
    metadata_file = directory / 'ownership.json'
    metadata = json.loads(metadata_file.read_text()) if metadata_file.exists() else {}
    paths = json.loads((directory / 'paths.json').read_text())
    # Check every modern preimage before the first write, including missing files.
    for index, record in metadata.items():
        source = directory / index
        require(source.is_file() and not source.is_symlink(), 'Missing or unsafe recovery preimage: ' + str(source))
        if len(record) == 4:
            require(file_hash(source) == record[3],
                    'Corrupt recovery preimage: ' + str(source))
    for index, name in enumerate(paths):
        path = Path(name)
        if only is not None and path not in only:
            continue
        safe(path)
        source = directory / str(index)
        if source.is_symlink():
            require(path in (ALIAS, DEFAULT, CHECK_LINK), 'Unexpected recovery symlink')
            set_unit_link(path, os.readlink(source))
        elif source.exists():
            uid, gid, mode = metadata.get(str(index), [source.stat().st_uid, source.stat().st_gid,
                                                     source.stat().st_mode & 0o7777])[:3]
            atomic(path, source, mode, (uid, gid))
        else:
            path.unlink(missing_ok=True)
    if only is not None:
        return
    journal = directory / 'services.json'
    if journal.is_file():
        for unit, disable, stop in reversed(json.loads(journal.read_text())):
            if stop and unit_status('is-active', unit) in ('active', 'activating'):
                run('systemctl', 'stop', unit)
            if disable:
                run('systemctl', 'disable', '--no-reload', unit)
    run('systemctl', 'daemon-reload')



@dataclass(frozen=True)
class Splash:
    entry: Path
    options: str
    images: list
    grub: bool
    hooks: str
    theme_hash: str
    stamp: Path

    @property
    def paths(self):
        paths = [MKINIT, PLYMOUTH, self.entry, *self.images, self.stamp]
        return paths + [GRUB_CONFIG] if self.grub else paths


BOOT_FAILURES = (ValueError, KeyError, OSError, subprocess.SubprocessError)


def plan_splash():
    try:
        entry, options, images, grub = boot_plan()
        hooks = update_hooks(MKINIT.read_text())
        theme_dir = Path('/usr/share/plymouth/themes') / THEME
        theme = theme_dir / f'{THEME}.plymouth'
        require(theme.is_file(), 'Packaged VOID splash is missing')
        theme_hash = run('sha256sum', str(theme), str(theme_dir / 'watermark.png'))
        splash = Splash(entry, options, images, grub, hooks, theme_hash, STATE / 'theme.sha256')
        for path in splash.paths:
            safe(path)
        plymouth = configparser.ConfigParser(interpolation=None)
        plymouth.read(PLYMOUTH)
        original = entry.read_text() if entry.is_file() else ''
        needs_uki = any('splash' not in shlex.split(uki_command_line(image)) for image in images if image.suffix == '.efi')
        if (hooks != MKINIT.read_text() or options != original or needs_uki
                or plymouth.get('Daemon', 'Theme', fallback='') != THEME
                or not splash.stamp.is_file() or splash.stamp.read_text() != theme_hash):
            return splash
        return None
    except BOOT_FAILURES + (configparser.Error,) as error:
        print(f'WARNING: Plymouth boot setup skipped: {error}', flush=True)
        return None


def apply_splash(splash):
    print('Configuring Plymouth and rebuilding the guest initramfs.', flush=True)
    atomic(MKINIT, splash.hooks.encode(), MKINIT.stat().st_mode & 0o777)
    mode = splash.entry.stat().st_mode & 0o777 if splash.entry.exists() else 0o644
    atomic(splash.entry, splash.options.encode(), mode)
    run('plymouth-set-default-theme', THEME)
    run('mkinitcpio', '-P')
    for image in splash.images:
        require(f'usr/share/plymouth/themes/{THEME}/{THEME}.plymouth' in run('lsinitcpio', '-l', str(image)),
                f'VOID splash was not embedded in {image.name}')
        if image.suffix == '.efi':
            require(shlex.split(uki_command_line(image)) == shlex.split(splash.options),
                    f'Unexpected embedded boot parameters in {image.name}')
    if splash.grub:
        with tempfile.TemporaryDirectory(prefix='pr-hypr-grub-') as name:
            generated = Path(name) / 'grub.cfg'
            run('grub-mkconfig', '-o', str(generated))
            run('grub-script-check', str(generated))
            result = generated.read_bytes()
            verify_grub(GRUB_CONFIG.read_bytes(), result)
            atomic(GRUB_CONFIG, result, GRUB_CONFIG.stat().st_mode & 0o777)
    atomic(splash.stamp, splash.theme_hash.encode(), 0o600)


def trusted(path, executable=False):
    safe(path)
    require(path.is_file(), f'Missing required file: {path}')
    for item in (path, *path.parents):
        info = item.stat()
        require(info.st_uid == 0 and not info.st_mode & 0o022,
                f'Unsafe ownership or permissions: {item}')
    require(os.access(path, os.X_OK if executable else os.R_OK), f'Inaccessible file: {path}')
    if executable:
        require(path.stat().st_mode & 0o005 == 0o005, f'Executable is not readable/executable by users: {path}')


def native_greetd(candidate):
    """Probe file parsing before an invalid VT override, without daemon privileges.

    This is deliberately not a pretend --check flag. A negative control detects
    changed parser ordering. Run without root, a terminal, or inherited secrets.
    """
    help_text = run('/usr/bin/greetd', '--help', include_stderr=True)
    require('--config' in help_text and '--vt' in help_text,
            'Installed greetd lacks the config/VT capabilities needed for an isolated parser probe')
    nobody = pwd.getpwnam('nobody')
    require(nobody.pw_uid != 0 and nobody.pw_gid != 0, 'Parser probe requires an unprivileged nobody account')
    with tempfile.TemporaryDirectory(prefix='pr-hypr-parser-') as name:
        directory = Path(name)
        directory.chmod(0o755)
        path = directory / 'candidate.conf'
        def probe(data):
            path.write_bytes(data)
            path.chmod(0o644)
            result = subprocess.run(['/usr/bin/greetd', '--config', str(path), '--vt', 'pr-hypr-invalid-vt'],
                                    stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5,
                                    user=nobody.pw_uid, group=nobody.pw_gid, extra_groups=[], cwd='/',
                                    env={'PATH': '/usr/bin', 'HOME': '/', 'LC_ALL': 'C'})
            return result.returncode == 1 and 'could not parse vt number:' in result.stderr
        baseline = b'[terminal]\nvt = "next"\n[default_session]\ncommand = "/usr/bin/true"\nuser = "greeter"\n'
        require(probe(baseline), 'Installed greetd does not expose a recognized safe parser boundary')
        require(not probe(b'[default_session]\n'), 'greetd parser probe ordering changed; refusing activation')
        require(probe(candidate), 'Installed greetd rejected candidate configuration; active login unchanged')
    event('Validation: installed greetd parser accepted candidate (unprivileged, before VT initialization)')


def greeter_arguments(data):
    lines = [line for line in data.decode().splitlines() if line.startswith('exec ')]
    require(len(lines) == 1, 'Expected one greeter exec command')
    arguments = shlex.split(lines[0])[1:]
    require(len(arguments) == 10 and arguments[0] == '/usr/bin/tuigreet'
            and arguments[1:4] == ['--time', '--width', '64']
            and arguments[4] == '--greeting' and arguments[6] == '--theme'
            and arguments[8:] == ['--cmd', str(SESSION_SCRIPT)], 'Unsupported tuigreet arguments')
    # Conservative portable Ratatui palette; --help alone does not validate colors.
    components = {'container', 'border', 'text', 'greet', 'prompt', 'input', 'time', 'action', 'button', 'title'}
    colors = set('black red green yellow blue magenta cyan gray darkgray lightred lightgreen lightyellow lightblue lightmagenta lightcyan white'.split())
    for item in arguments[7].split(';'):
        key, separator, color = item.partition('=')
        require(separator and key in components and (color in colors or re.fullmatch(r'#[0-9a-fA-F]{6}', color)),
                'Unsupported tuigreet theme component/color')
    return arguments


def validate_tuigreet(args):
    help_text = run('/usr/bin/tuigreet', '--help', include_stderr=True)
    options = (args[index] for index in (1, 2, 4, 6, 8))
    require(all(re.search(r'(?<![\w-])' + re.escape(option) + r'(?![\w-])', help_text) for option in options),
            'Installed tuigreet lacks required options')
    # Use the real option parser in help mode; no greeter or PAM session starts.
    run(*args, '--help')
    event('Validation: installed tuigreet accepts required command-line capabilities')


def validate_login(data):
    event('Stage: validate login candidate')
    run('pacman', '-Q', 'greetd', 'greetd-tuigreet', 'hyprland', 'python', 'systemd')
    for executable in ('/usr/bin/greetd', '/usr/bin/tuigreet', '/usr/bin/Hyprland',
                       '/usr/bin/sh', '/usr/bin/python3', '/usr/bin/systemctl',
                       '/usr/bin/systemd-analyze', '/usr/bin/loginctl', '/usr/bin/journalctl', '/usr/bin/pacman'):
        # Arch /usr/bin/sh may be a package-owned symlink; validate its target too.
        trusted(Path(executable).resolve(), executable=True)
    for filename in FILENAMES:
        trusted(DATA / filename)
    for path in (*MANAGED, CHECK_LINK, ALIAS, DEFAULT):
        safe(path)
        for parent in path.parents:
            if parent.exists():
                info = parent.stat()
                require(info.st_uid == 0 and not info.st_mode & 0o022 and info.st_mode & 0o001,
                        f'Unsafe or inaccessible login directory: {parent}')
    require(pwd.getpwnam('greeter').pw_uid != 0, 'greeter must be unprivileged')
    try:
        import tomllib
    except ImportError as error:
        raise ValueError('System activation requires Python 3.11+ tomllib on Arch') from error
    config = tomllib.loads(data[0].decode())
    require(config == {'terminal': {'vt': 'next'}, 'default_session': {
        'command': str(GREETER_SCRIPT), 'user': 'greeter'}}, 'Unexpected greetd candidate shape')
    require(b"'''" not in data[0] and b'"""' not in data[0], 'greetd does not accept TOML multiline strings')
    native_greetd(data[0])
    args = greeter_arguments(data[2])
    validate_tuigreet(args)
    require('--config' in run('/usr/bin/Hyprland', '--help', include_stderr=True), 'Hyprland lacks --config')
    sudo_user = os.environ.get('SUDO_USER')
    require(sudo_user and sudo_user != 'root', 'Activate through sudo as the intended desktop user')
    account = pwd.getpwnam(sudo_user)
    require(account.pw_uid != 0, 'The intended desktop account must be unprivileged')
    config_path = Path(account.pw_dir) / '.config/hypr/hyprland.lua'
    require(config_path.is_file(), 'Deploy user Hyprland configuration before activation')
    readable = subprocess.run(['/usr/bin/python3', '-I', '-c',
                               'import os,sys; sys.exit(0 if os.access(sys.argv[1], os.R_OK) else 1)', str(config_path)],
                              user=account.pw_uid, group=account.pw_gid,
                              extra_groups=os.getgrouplist(sudo_user, account.pw_gid), cwd='/',
                              env={'PATH': '/usr/bin', 'HOME': account.pw_dir, 'LC_ALL': 'C'},
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=5)
    require(readable.returncode == 0, 'Authenticated user cannot read the intended Hyprland configuration')
    with tempfile.TemporaryDirectory(prefix='pr-hypr-shell-') as name:
        for index in (2, 3):
            script = Path(name) / FILENAMES[index]
            script.write_bytes(data[index])
            run('/usr/bin/sh', '-n', str(script))
    validate_units(data[1], zip(FILENAMES[4:], data[4:]))
    event('Validation: TOML, launchers, packages, executables, user configuration and systemd passed')


def validate_units(override, extra_units=()):
    manager = Path('/usr/lib/systemd/system/greetd.service')
    trusted(manager)
    for base in ('/etc/systemd/system', '/run/systemd/system'):
        require(not (Path(base) / 'greetd.service').exists()
                and not (Path(base) / 'greetd.service').is_symlink(),
                'Custom or masked greetd unit requires manual review before activation')
    require('Alias=display-manager.service' in manager.read_text(), 'Missing standard display manager alias')
    with tempfile.TemporaryDirectory(prefix='pr-hypr-unit-') as name:
        directory = Path(name)
        unit = directory / 'greetd.service'
        unit.write_bytes(manager.read_bytes())
        dropins = directory / 'greetd.service.d'
        dropins.mkdir()
        # Refuse competing ExecStart overrides before changing system files.
        for base in ('/usr/lib/systemd/system', '/run/systemd/system', '/etc/systemd/system'):
            for path in (Path(base) / 'greetd.service.d').glob('*.conf'):
                if path == UNIT:
                    continue
                trusted(path)
                require(not re.search(r'^\s*ExecStart\s*=', path.read_text(), re.M),
                        f'Competing greetd ExecStart override: {path}')
                (dropins / path.name).write_bytes(path.read_bytes())
        if override is not None:
            (dropins / UNIT.name).write_bytes(override)
        units = [str(unit)]
        for filename, value in extra_units:
            path = directory / filename
            path.write_bytes(value)
            units.append(str(path))
        run('systemd-analyze', 'verify', *units)


def graphical_sessions():
    sessions = run('loginctl', 'list-sessions', '--no-legend', '--no-pager')
    for line in sessions.splitlines():
        session = line.split()[0]
        if run('loginctl', 'show-session', session, '-p', 'Type', '--value').strip() in ('x11', 'wayland'):
            return True
    return False


def login_health(samples=6, interval=3, since=None):
    event('Stage: observe greetd health')
    previous_restarts = None
    for index in range(samples):
        values = run('systemctl', 'show', 'greetd.service', '-p', 'ActiveState', '-p', 'SubState',
                     '-p', 'Result', '-p', 'NRestarts', '-p', 'ExecMainStatus')
        state = dict(line.split('=', 1) for line in values.splitlines() if '=' in line)
        require(state.get('ActiveState') == 'active' and state.get('SubState') == 'running'
                and state.get('Result') == 'success' and state.get('ExecMainStatus') == '0',
                'greetd is unhealthy (inactive, crash, parse failure or start-limit-hit); inspect journalctl -u greetd')
        restarts = int(state['NRestarts'])
        require(restarts == 0 and previous_restarts in (None, restarts), 'greetd restarted during health observation')
        previous_restarts = restarts
        require(greeter_alive() or graphical_sessions(),
                'No running tuigreet or authenticated graphical session; inspect journalctl -u greetd')
        if index + 1 < samples:
            time.sleep(interval)
    arguments = ['journalctl', '-b', '-u', 'greetd.service', '--no-pager', '-o', 'cat']
    if since is not None:
        arguments.extend(['--since', since])
    journal = run(*arguments).lower()
    require(not any(marker in journal for marker in ('configuration error', 'unable to read default_session',
                                                    'start-limit-hit', 'start request repeated too quickly')),
            'greetd journal contains a configuration/start-limit failure during this boot')
    event('Health: greetd and greeter/session remained available without restarts for the observation window')


def greeter_alive():
    try:
        uid = pwd.getpwnam('greeter').pw_uid
    except KeyError:
        return False
    for process in Path('/proc').glob('[0-9]*'):
        try:
            if process.stat().st_uid == uid and (process / 'exe').resolve() == Path('/usr/bin/tuigreet'):
                return True
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
    return False


def pointer_directory(pointer):
    name = pointer.read_text()
    require(re.fullmatch(r'backup-[a-zA-Z0-9_-]+', name), 'Invalid recovery point')
    directory = STATE / name
    require(directory.is_dir() and not directory.is_symlink(), 'Missing recovery point')
    return directory


def rollback_transaction(directory):
    try:
        restore(directory)
        for marker in ('pending', 'awaiting-boot'):
            (STATE / marker).unlink(missing_ok=True)
        atomic(directory / 'rolled-back', b'Configuration restored; running graphical sessions preserved\n', 0o600)
        event('Rollback completed; running display managers were not restarted')
    except BaseException:
        event('ROLLBACK FAILED. Keep this recovery point: ' + str(directory) + '. TTY: ' + RECOVERY + ' --rollback; or --minimal')
        raise


def minimal_login():
    """Explicit emergency recovery; preserve a preimage even if previous backups broke."""
    event('Stage: emergency minimal login (custom visuals disabled)')
    candidate = b'[terminal]\nvt = "next"\n[default_session]\ncommand = "/usr/bin/tuigreet --time --cmd /usr/bin/Hyprland"\nuser = "greeter"\n'
    for executable in ('/usr/bin/greetd', '/usr/bin/tuigreet', '/usr/bin/Hyprland'):
        trusted(Path(executable), executable=True)
    native_greetd(candidate)
    require(pwd.getpwnam('greeter').pw_uid != 0, 'Invalid greeter user')
    help_text = run('/usr/bin/tuigreet', '--help', include_stderr=True)
    require('--time' in help_text and '--cmd' in help_text, 'Emergency tuigreet options unavailable')
    override = b'[Service]\nExecStart=\nExecStart=/usr/bin/greetd --config /etc/greetd/pr-hypr.toml\n'
    validate_units(override)
    # Never overwrite latest; failed preimages remain inspectable.
    old_pending = (STATE / 'pending').read_bytes() if (STATE / 'pending').exists() else None
    directory = backup([GREETER, UNIT, ALIAS, DEFAULT, CHECK_LINK])
    try:
        atomic(GREETER, candidate)
        atomic(UNIT, override)
        set_unit_link(ALIAS, Path('/usr/lib/systemd/system/greetd.service'))
        set_unit_link(DEFAULT, Path('/usr/lib/systemd/system/graphical.target'))
        CHECK_LINK.unlink(missing_ok=True)
        run('systemctl', 'daemon-reload')
    except BaseException:
        rollback_transaction(directory)
        if old_pending is not None:
            atomic(STATE / 'pending', old_pending, 0o600)
        raise
    (STATE / 'pending').unlink(missing_ok=True)
    (STATE / 'awaiting-boot').unlink(missing_ok=True)
    event('Minimal login configured; from TTY with no graphical session: sudo systemctl reset-failed greetd; sudo systemctl restart greetd')


def disable_login():
    vendor = Path('/etc/greetd/greetd.conf')
    if not vendor.is_file():
        vendor = Path('/etc/greetd/config.toml')
    trusted(vendor)
    native_greetd(vendor.read_bytes())
    validate_units(None)
    directory = backup([UNIT, CHECK_LINK])
    try:
        UNIT.unlink(missing_ok=True)
        CHECK_LINK.unlink(missing_ok=True)
        run('systemctl', 'daemon-reload')
    except BaseException:
        rollback_transaction(directory)
        raise
    (STATE / 'pending').unlink(missing_ok=True)
    (STATE / 'awaiting-boot').unlink(missing_ok=True)
    event('Project login override disabled; vendor configuration selected. Running sessions preserved.')


def boot_check():
    pending, awaiting = STATE / 'pending', STATE / 'awaiting-boot'
    pointer = pending if pending.exists() else awaiting
    if not pointer.exists():
        return
    directory = pointer_directory(pointer)
    # Do not validate an old running service against newly installed files.
    boot_id = Path('/proc/sys/kernel/random/boot_id').read_text()
    if pointer == awaiting and (directory / 'boot-id').read_text() == boot_id:
        event('Health deferred until next boot; current graphical session preserved')
        return
    attempted = directory / 'boot-attempted'
    require(not attempted.exists(),
            'Recovery already attempted once. TTY recovery required: ' + RECOVERY + ' --rollback or --minimal')
    atomic(attempted, b'One bounded boot check/recovery attempt\n', 0o600)
    try:
        require(pointer != pending, 'Interrupted system activation')
        login_health()
        awaiting.unlink()
        atomic(directory / 'healthy', b'Boot startup verified; authenticated desktop still requires manual review\n', 0o600)
        event('Committed login transaction after boot health verification')
        return
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        event('Boot health failed: ' + str(error))
    # A previous display manager can be restored without touching a logged-in user.
    try:
        has_graphics = graphical_sessions()
    except (ValueError, OSError, subprocess.SubprocessError):
        has_graphics = True
        event('Session state unavailable; restore files and defer service activation for safety')
    if not has_graphics and unit_status('is-active', 'greetd.service') in ('active', 'activating'):
        run('systemctl', 'stop', 'greetd.service')
    rollback_transaction(directory)
    if has_graphics:
        event('Restored files; graphical session active, so service activation deferred. ' + RECOVERY + ' --rollback')
        return
    if ALIAS.is_symlink():
        try:
            since = f'@{time.time():.6f}'
            run('systemctl', 'reset-failed', ALIAS.resolve().name)
            run('systemctl', 'start', ALIAS.resolve().name)
            if ALIAS.resolve().name == 'greetd.service':
                login_health(since=since)
            elif unit_status('is-active', ALIAS.resolve().name) != 'active':
                raise ValueError('Previous display manager failed')
            return
        except (ValueError, OSError, subprocess.SubprocessError):
            event('Previous display manager did not recover; installing emergency login once')
    minimal_login()
    since = f'@{time.time():.6f}'
    run('systemctl', 'reset-failed', 'greetd.service')
    run('systemctl', 'start', 'greetd.service')
    login_health(since=since)


def activate():
    data = [(DATA / filename).read_bytes() for filename in FILENAMES]
    validate_login(data)
    splash = plan_splash()
    manager = Path('/usr/lib/systemd/system/greetd.service')
    require(manager.is_file() and 'Alias=display-manager.service' in manager.read_text(),
            'Installed greetd service does not provide the standard display manager alias')
    login_paths = [*MANAGED, CHECK_LINK, ALIAS, DEFAULT]
    for path in login_paths:
        safe(path)
    default_unit = run('systemctl', 'get-default').strip()
    require(default_unit in ('graphical.target', 'multi-user.target'),
            'The default systemd target is not a standard login target')
    graphical = Path('/usr/lib/systemd/system/graphical.target')
    require(graphical.is_file(), 'The standard graphical target is missing')
    login_current = (default_unit == 'graphical.target'
                     and ALIAS.is_symlink() and ALIAS.resolve() == manager
                     and CHECK_LINK.is_symlink() and CHECK_LINK.resolve() == CHECK_TIMER
                     and all(path.is_file() and path.read_bytes() == value
                             and path.stat().st_uid == 0
                             and path.stat().st_mode & 0o777 == (0o755 if path in (GREETER_SCRIPT, SESSION_SCRIPT) else 0o644)
                             for path, value in zip(MANAGED, data)))
    if (STATE / 'awaiting-boot').exists():
        require(login_current, 'Previous login change awaits boot verification; reboot or --rollback before replacing it')
        event('Identical login deployment already awaits boot verification; recovery point retained')
        return
    services = service_changes()
    if not splash and login_current and not services:
        print('VOID login and desktop services are already configured.')
        return
    selected = (splash.paths if splash else []) + (login_paths if not login_current else [])
    event('Stage: back up system UI paths: ' + ', '.join(map(str, selected)))
    directory = backup(selected, services)
    atomic(directory / 'boot-id', Path('/proc/sys/kernel/random/boot_id').read_bytes(), 0o600)
    event('Recovery point: ' + str(directory))
    try:
        if not login_current:
            # Arm recovery before changing the boot or login configuration.
            for index in (4, 5):
                atomic(MANAGED[index], data[index])
            set_unit_link(CHECK_LINK, CHECK_TIMER)
        if splash:
            try:
                apply_splash(splash)
            except BOOT_FAILURES as error:
                restore(directory, only=splash.paths)
                print(f'WARNING: Plymouth boot setup was rolled back: {error}', flush=True)
        if not login_current:
            for path, value in zip(MANAGED[:4], data[:4]):
                atomic(path, value, 0o755 if path in (GREETER_SCRIPT, SESSION_SCRIPT) else 0o644)
            previous_manager = ALIAS.resolve() if ALIAS.is_symlink() else None
            set_unit_link(ALIAS, manager)
            if default_unit == 'multi-user.target':
                run('systemctl', 'set-default', 'graphical.target')
            run('systemctl', 'daemon-reload')
            require(ALIAS.resolve() == manager, 'greetd was not selected')
            effective = run('systemctl', 'show', 'greetd.service', '-p', 'ExecStart', '--value')
            require('argv[]=/usr/bin/greetd --config /etc/greetd/pr-hypr.toml ;' in effective,
                    'Effective greetd ExecStart differs from validated configuration')
            run('systemd-analyze', 'verify', 'greetd.service', CHECK_UNIT.name, CHECK_TIMER.name)
            if previous_manager and previous_manager != manager:
                previous = subprocess.run(['systemctl', 'is-enabled', previous_manager.name],
                                          capture_output=True, text=True)
                require(previous.stdout.strip() not in ('enabled', 'enabled-runtime'),
                        'Previous display manager is independently enabled; kept the prior configuration')
        for unit, enable, start in services:
            if enable:
                run('systemctl', 'enable', unit)
            if start:
                run('systemctl', 'start', unit)
        if not login_current:
            atomic(STATE / 'awaiting-boot', directory.name.encode(), 0o600)
        atomic(STATE / 'latest', directory.name.encode(), 0o600)
    except BaseException:
        rollback_transaction(directory)
        raise
    (STATE / 'pending').unlink()
    event('Files validated and applied. Login startup UNVERIFIED until next boot; recovery: ' + RECOVERY + ' --rollback')


def main():
    global LOG_READY
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--rollback', action='store_true', help='Restore the pending or latest system UI change')
    mode.add_argument('--boot-check', action='store_true', help='Bounded boot health check and recovery (timer)')
    mode.add_argument('--minimal', action='store_true', help='Configure emergency plain tuigreet login')
    mode.add_argument('--disable-login', action='store_true', help='Validate and select the vendor greetd configuration')
    args = parser.parse_args()
    require(os.geteuid() == 0, 'System UI activation requires sudo')
    require(not any(parent.is_symlink() for parent in STATE.parents), 'Unsafe system UI state parent')
    STATE.mkdir(parents=True, mode=0o700, exist_ok=True)
    require(not STATE.is_symlink() and STATE.stat().st_uid == 0 and not STATE.stat().st_mode & 0o077,
            'Unsafe system UI state directory')
    LOG_READY = True
    with (STATE / 'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        pending = STATE / 'pending'
        if args.boot_check:
            boot_check()
        elif args.minimal:
            minimal_login()
        elif args.disable_login:
            require(not pending.exists(), 'Recover interrupted activation with --rollback or --minimal first')
            disable_login()
        elif args.rollback:
            awaiting = STATE / 'awaiting-boot'
            pointer = pending if pending.exists() else awaiting if awaiting.exists() else STATE / 'latest'
            require(pointer.is_file(), 'No system UI recovery point was recorded')
            directory = pointer_directory(pointer)
            require(not (directory / 'rolled-back').exists() or pending.exists(),
                    'Recovery point already restored; use --minimal if login is still broken')
            rollback_transaction(directory)
        else:
            require(not pending.exists(), 'An interrupted system UI change is pending recovery')
            activate()


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        main()
    except (ValueError, KeyError, OSError, subprocess.SubprocessError, KeyboardInterrupt) as error:
        event(f'System UI setup failed: {error}. TTY recovery: {RECOVERY} --rollback or --minimal')
        raise SystemExit(2)
