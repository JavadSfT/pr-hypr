"""Self-contained remote transaction worker. Input/output JSON, no third-party modules."""
import ast
import base64
import contextlib
import configparser
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import time
import uuid


class ConfigFailure(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise ValueError(message)


def run(args, env=None, check=True):
    result = subprocess.run(args, text=True, capture_output=True, timeout=30, check=False, env=env)
    if check and result.returncode:
        raise RuntimeError(f'{args[0]} failed ({result.returncode}): ' + result.stdout + result.stderr)
    return result


def rel(value):
    need(isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_./-]+', value) and all(x not in ('', '.', '..') for x in value.split('/')), 'Unsafe path')
    return value


def safe(base, relative):
    """Reject every symlink and unexpected file type, including dangling links."""
    rel(relative)
    need(base.is_absolute(), 'Absolute base required')
    p = Path(base.anchor)
    for part in (*base.parts[1:], *Path(relative).parts):
        p /= part
        need(not p.is_symlink(), f'Symlink rejected: {p}')
        if p.exists():
            need(p.is_dir() or p.is_file(), f'Unsupported file: {p}')
    need(p.is_relative_to(base), 'Path escaped base')
    return p


def atomic(path, data, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(prefix='.hypr-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(name, mode)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def save(path, data):
    atomic(path, (json.dumps(data, indent=2) + '\n').encode())


def record(directory, level, message):
    path = safe(directory, 'events.jsonl')
    with path.open('a') as stream:
        stream.write(json.dumps(dict(timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(), level=level, message=message)) + '\n')
        stream.flush()
        os.fsync(stream.fileno())


def load(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


COMPONENT_PATHS = {'hyprland': 'hypr', 'waybar': 'waybar', 'kitty': 'kitty', 'wofi': 'wofi', 'mako': 'mako', 'hyprpaper': 'hyprpaper', 'hyprlock': 'hypr', 'hypridle': 'hypr', 'environment': 'environment.d', 'gtk': 'gtk-3.0', 'fastfetch': 'fastfetch', 'system-ui': 'pr-hypr/system-ui', 'vscode': 'pr-hypr/vscode', 'thunar': 'pr-hypr/thunar'}


def validate_manifest(manifest):
    need(manifest.get('schema') == 1 and manifest.get('profile') in ('vm', 'workstation'), 'Unsupported manifest')
    need(isinstance(manifest.get('files'), dict) and manifest['files'], 'Empty manifest')
    for name, info in manifest['files'].items():
        rel(name)
        component = info.get('component')
        need(component in COMPONENT_PATHS and name.startswith(COMPONENT_PATHS[component] + '/'), 'Unapproved destination')
        if component == 'fastfetch':
            need(name == 'fastfetch/pr-hypr.json', 'Unapproved Fastfetch path')
        if component == 'vscode':
            need(name in ('pr-hypr/vscode/launch.sh', 'pr-hypr/vscode/User/settings.json'), 'Unapproved VS Code path')
        if component == 'thunar':
            need(name == 'pr-hypr/thunar/launch.sh', 'Unapproved Thunar path')
        if component == 'system-ui':
            need(name in ('pr-hypr/system-ui/greetd.toml', 'pr-hypr/system-ui/pr-hypr-void.plymouth',
                          'pr-hypr/system-ui/watermark.png', 'pr-hypr/system-ui/greetd.service.conf',
                          'pr-hypr/system-ui/greeter.sh', 'pr-hypr/system-ui/session.sh',
                          'pr-hypr/system-ui/pr-hypr-login-check.service', 'pr-hypr/system-ui/pr-hypr-login-check.timer'),
                 'Unapproved system UI staging path')
        if name.startswith('hypr/'):
            if component == 'hyprlock':
                need(name == 'hypr/hyprlock.conf', 'Unapproved lock path')
            elif component == 'hypridle':
                need(name == 'hypr/hypridle.conf', 'Unapproved idle path')
            else:
                need(name in ('hypr/hyprland.lua', 'hypr/profile.lua') or name.startswith('hypr/modules/') or name in (
                    'hypr/scripts/power-menu.sh', 'hypr/scripts/screenshot.sh', 'hypr/scripts/shortcuts.py',
                    'hypr/scripts/app-launcher.py',
                    'hypr/scripts/session-layout.py',
                    'hypr/scripts/wallpaper.sh', 'hypr/scripts/terminal-greeting.sh', 'hypr/scripts/terminal-messages.txt',
                ), 'User-local path is protected')
        need(re.fullmatch(r'[a-f0-9]{64}', info.get('sha256', '')), 'Invalid hash')
        need(type(info.get('mode')) is int and 0 <= info['mode'] <= 0o755 and not info['mode'] & 0o022, 'Unsafe permissions')
    return manifest


def structural(name, data):
    """Conservative text/shape checks; never a substitute for native semantics."""
    if name.endswith('.png'):
        need(len(data) >= 33 and len(data) <= 20 * 1024 * 1024 and data[:8] == b'\x89PNG\r\n\x1a\n' and data[12:16] == b'IHDR', 'Invalid wallpaper PNG')
        width, height = struct.unpack('>II', data[16:24])
        need(0 < width <= 16384 and 0 < height <= 16384, 'Invalid wallpaper dimensions')
        return None
    text = data.decode('utf-8')
    need('\x00' not in text, f'NUL byte in configuration: {name}')
    if name == 'hyprpaper/backend':
        need(text.strip() in ('swaybg', 'hyprpaper'), 'Invalid wallpaper backend')
    if name.endswith(('.ini', '.plymouth')):
        parser = configparser.ConfigParser(interpolation=None)
        parser.read_string(text)
    if name in ('kitty/launch_wrapper.py', 'hypr/scripts/shortcuts.py', 'hypr/scripts/session-layout.py', 'hypr/scripts/app-launcher.py'):
        ast.parse(text, filename=name)
    if name.endswith('/greetd.toml'):
        try:
            import tomllib
        except ImportError:
            pass
        else:
            config = tomllib.loads(text)
            need(config == {'terminal': {'vt': 'next'}, 'default_session': {
                'command': '/etc/greetd/pr-hypr-greeter.sh', 'user': 'greeter'}}
                 and "'''" not in text and '"""' not in text,
                 'Invalid staged greetd configuration')
    if name.endswith('.json') or name == 'waybar/config':
        json.loads(text)
    if name.endswith('.jsonc'):
        raise ValueError('JSONC requires a JSONC-aware validator; this baseline accepts strict JSON only')
    if name.endswith('.css') or name in ('hypr/hyprlock.conf', 'hypr/hypridle.conf', 'hyprpaper/hyprpaper.conf'):
        # Ignore comments and quoted literals before checking brace nesting.
        cleaned = re.sub(r"""/\*.*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'""", "", text, flags=re.S)
        if not name.endswith('.css'):
            cleaned = re.sub(r'(?m)^\s*#.*$', '', cleaned)
        depth = 0
        for character in cleaned:
            depth += (character == '{') - (character == '}')
            need(depth >= 0, f'Unbalanced braces: {name}')
        need(depth == 0, f'Unbalanced braces: {name}')
    if name in ('mako/config', 'wofi/config') or name.startswith('environment.d/'):
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith('#') or (name == 'mako/config' and line.startswith('[') and line.endswith(']')):
                continue
            need(re.match(r'^[A-Za-z_][A-Za-z0-9_-]*\s*=', line), f'Expected key=value in {name}')
    return text


def session(selection='', env=None):
    env = dict(os.environ if env is None else env)
    uid = os.getuid()
    runtime = Path('/run/user') / str(uid)
    if not runtime.is_dir() or runtime.stat().st_uid != uid or not shutil.which('hyprctl'):
        return None, 'No active graphical session; runtime reload and validation skipped'
    env['XDG_RUNTIME_DIR'] = str(runtime)
    result = run(['hyprctl', '-j', 'instances'], env=env)
    # v0.57.0 hyprctl removes the opening bracket on an empty instance list.
    instances = [] if result.stdout.strip() == ']' else json.loads(result.stdout)
    need(isinstance(instances, list), 'Unexpected hyprctl instance response')
    # Enumeration can include stale instances; only sockets owned by this user qualify.
    instances = [i for i in instances if re.fullmatch(r'[A-Za-z0-9_-]+', i.get('instance', '')) and (runtime / 'hypr' / i['instance'] / '.socket.sock').exists() and (runtime / 'hypr' / i['instance'] / '.socket.sock').stat().st_uid == uid]
    if not instances:
        return None, 'No active graphical session; runtime reload and validation skipped'
    if selection:
        instances = [i for i in instances if i['instance'] == selection]
        need(len(instances) == 1, 'Selected instance is not active')
    if not instances:
        return None, 'No active graphical session; runtime reload and validation skipped'
    if len(instances) != 1:
        return None, 'Multiple Hyprland instances; set INSTANCE; reload skipped'
    instance = instances[0]
    env['HYPRLAND_INSTANCE_SIGNATURE'] = instance['instance']
    display = instance.get('wl_socket', '')
    need(re.fullmatch(r'wayland-[0-9]+', display), 'Invalid discovered Wayland socket')
    socket = runtime / display
    need(socket.exists() and socket.stat().st_uid == uid, 'Wayland socket missing or foreign')
    env['WAYLAND_DISPLAY'] = display
    # Prefer the user manager bus only at its well-known, user-owned socket.
    bus = runtime / 'bus'
    if bus.exists() and bus.stat().st_uid == uid:
        env['DBUS_SESSION_BUS_ADDRESS'] = 'unix:path=' + str(bus)
    else:
        env.pop('DBUS_SESSION_BUS_ADDRESS', None)
    return env, 'Selected compositor ' + instance['instance']


def user_processes(name):
    found = []
    for proc in Path('/proc').iterdir():
        if not proc.name.isdigit():
            continue
        try:
            if proc.stat().st_uid == os.getuid() and (proc / 'comm').read_text().strip() == name:
                found.append(int(proc.name))
        except OSError:
            continue
    return found


def processes(name, env):
    """Signal only same-UID exact executable matches in the selected compositor."""
    matches = []
    for proc in Path('/proc').iterdir():
        if not proc.name.isdigit():
            continue
        try:
            if proc.stat().st_uid != os.getuid() or (proc / 'comm').read_text().strip() != name:
                continue
            values = dict(x.split(b'=', 1) for x in (proc / 'environ').read_bytes().split(b'\0') if b'=' in x)
            if values.get(b'HYPRLAND_INSTANCE_SIGNATURE', b'').decode() == env['HYPRLAND_INSTANCE_SIGNATURE'] and values.get(b'WAYLAND_DISPLAY', b'').decode() == env['WAYLAND_DISPLAY']:
                matches.append(int(proc.name))
        except (OSError, UnicodeError, ValueError):
            continue
    return matches


def wallpaper_backend():
    path = safe(Path.home() / '.config', 'hyprpaper/backend')
    backend = path.read_text().strip() if path.exists() else 'hyprpaper'
    need(backend in ('hyprpaper', 'swaybg'), 'Invalid managed wallpaper backend')
    return backend


def start_background(name, env):
    """Launch one daemon in the discovered session with detached, private log output."""
    backend = wallpaper_backend() if name == 'hyprpaper' else name
    commands = {
        'waybar': ['waybar', '--config', str(Path.home() / '.config/waybar/config'), '--style', str(Path.home() / '.config/waybar/style.css')],
        'mako': ['mako', '--config', str(Path.home() / '.config/mako/config')],
        'hyprpaper': ['hyprpaper', '--config', str(Path.home() / '.config/hyprpaper/hyprpaper.conf')],
    }
    if name == 'hyprpaper' and backend == 'swaybg':
        commands[name] = ['swaybg', '-i', str(Path.home() / '.config/hyprpaper/obsidian.png'), '-m', 'fill']
    need(name in commands and shutil.which(commands[name][0]), f'{name} is missing; install declared desktop dependencies explicitly')
    logs = safe(Path(env['XDG_RUNTIME_DIR']), 'pr-hypr')
    logs.mkdir(mode=0o700, exist_ok=True)
    logfile = safe(logs, name + '.log')
    runtime_env = dict(env, XDG_CONFIG_HOME=str(Path.home() / '.config'), XDG_CURRENT_DESKTOP='Hyprland', XDG_SESSION_TYPE='wayland')
    with logfile.open('ab') as stream:
        child = subprocess.Popen(commands[name], env=runtime_env, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True, close_fds=True)
    started_at = time.monotonic()
    deadline = started_at + 4
    while time.monotonic() < deadline:
        if child.poll() is not None:
            raise RuntimeError(f'{name} exited during startup; inspect {logfile}: ' + logfile.read_text(errors='replace')[-1200:])
        if time.monotonic() - started_at >= 0.5 and processes(backend, runtime_env):
            return f'{name} [{backend}]: started in selected session (log: {logfile})'
        time.sleep(0.1)
    raise RuntimeError(f'{name} did not enter the selected session; inspect {logfile}')


def stop_background(name, env):
    for pid in processes(name, env):
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            continue
    deadline = time.monotonic() + 4
    while processes(name, env) and time.monotonic() < deadline:
        time.sleep(0.1)
    need(not processes(name, env), f'{name} did not stop; refusing a duplicate daemon')


def reload_components(components, selection='', only_missing=False):
    messages = []
    env, description = session(selection)
    messages.append(description)
    if env is None:
        return messages
    for component in sorted(components):
        process_name = wallpaper_backend() if component == 'hyprpaper' else component
        if component == 'hyprpaper':
            stop_background('swaybg' if process_name == 'hyprpaper' else 'hyprpaper', env)
        if only_missing and component in ('waybar', 'mako', 'hyprpaper'):
            if processes(process_name, env):
                messages.append(component + ': already running in selected session')
            elif component == 'mako' and user_processes('mako'):
                messages.append('mako: another session owns notifications; startup skipped')
            else:
                messages.append(start_background(component, env))
            continue
        if component == 'hyprpaper':
            stop_background(process_name, env)
            messages.append(start_background(component, env))
        elif component == 'hyprland':
            run(['hyprctl', 'reload'], env=env)
            time.sleep(0.25)
            errors = run(['hyprctl', '-j', 'configerrors'], env=env).stdout.strip()
            parsed = json.loads(errors)
            need(isinstance(parsed, list) and all(isinstance(line, str) for line in parsed), 'Unexpected configerrors response; runtime acceptance unverified')
            parsed = [line for line in parsed if line.strip()]
            if parsed:
                raise ConfigFailure('Hyprland rejected configuration: ' + json.dumps(parsed))
            messages.append('Hyprland reload accepted; configerrors empty')
        elif component in ('waybar', 'kitty'):
            pids = processes(component, env)
            if not pids:
                if component == 'waybar':
                    messages.append(start_background(component, env))
                else:
                    messages.append(component + ': next terminal launch required')
            for pid in pids:
                os.kill(pid, signal.SIGUSR2 if component == 'waybar' else signal.SIGUSR1)
            if pids:
                messages.append(component + ': reload signal delivered; visual acceptance unverified')
        elif component == 'mako':
            if not processes('mako', env):
                if user_processes('mako'):
                    messages.append('mako: another session owns notifications; reload skipped')
                    continue
                messages.append(start_background('mako', env))
            if 'DBUS_SESSION_BUS_ADDRESS' not in env:
                messages.append('mako: user bus unavailable; reload skipped')
                continue
            run(['makoctl', 'reload'], env=env)
            run(['makoctl', 'list'], env=env)
            messages.append('mako: reload and IPC health check passed')
        elif component == 'vscode':
            messages.append('vscode: use Super+Shift+V; reopen the themed instance if needed')
        else:
            messages.append(component + ': next launch/login or reviewed manual restart required')
    return messages


class Worker:
    def __init__(self, home=None):
        self.home = Path(home or Path.home()).absolute()
        self.config = safe(self.home, '.config')
        state_env = os.environ.get('XDG_STATE_HOME') if home is None else None
        state_base = Path(state_env) if state_env else self.home / '.local/state'
        need(state_base.is_absolute() and state_base.is_relative_to(self.home), 'XDG_STATE_HOME must be within HOME')
        self.state = safe(self.home, str(state_base.relative_to(self.home) / 'hypr-framework'))

    @contextlib.contextmanager
    def lock(self):
        self.state.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = safe(self.state, 'transaction.lock')
        with path.open('a') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as e:
                raise ValueError('Another deployment or rollback holds the lock') from e
            yield

    def previous(self):
        previous = load(safe(self.state, 'current.json'), {'manifest': {'schema': 1, 'profile': 'vm', 'files': {}}, 'id': None})
        if previous['manifest']['files']:
            validate_manifest(previous['manifest'])
        return previous

    def plan(self, manifest):
        validate_manifest(manifest)
        previous = self.previous()
        old = previous['manifest']['files']
        changes = {}
        for name in sorted(set(old) | set(manifest['files'])):
            path = safe(self.config, name)
            need(not path.exists() or path.is_file(), 'Destination is not a regular file')
            current = digest(path)
            desired = manifest['files'].get(name)
            if name in old and current != old[name]['sha256']:
                need(current is None and not desired, f'Managed file drift: {name}; recover or reconcile before deployment')
            if desired and (name not in old or current != desired['sha256'] or (path.stat().st_mode & 0o777) != desired['mode']):
                changes[name] = 'update' if current else 'create'
            elif not desired and name in old:
                changes[name] = 'delete'
        return changes

    def compatible(self):
        need(shutil.which('Hyprland'), 'Hyprland missing; run documented dependency installation')
        version = run(['Hyprland', '--version']).stdout
        need(re.search(r'\b0\.57\.\d+\b', version), 'Supported Hyprland range: 0.57.x Lua only; inspect docs before upgrading')
        legacy = safe(self.config, 'hypr/hyprland.conf')
        need(not legacy.exists(), 'Legacy hyprland.conf detected; archive it manually after review and use explicit Lua --config')
        return version.strip()

    def staged_validation(self, stage, manifest):
        for name, entry in manifest['files'].items():
            path = safe(stage / 'files', name)
            need(path.is_file() and digest(path) == entry['sha256'], f'Staged checksum mismatch: {name}')
            structural(name, path.read_bytes())
            if path.suffix == '.sh':
                run(['bash', '-n', str(path)])
            if path.suffix == '.lua':
                need(shutil.which('luac'), 'luac is required for staged Lua syntax checks (Arch lua package)')
                run(['luac', '-p', str(path)])
        # Modules use an explicit base path, so verification runs against a rewritten
        # temporary entrypoint pointing at the complete staged tree, not live files.
        original = (stage / 'files/hypr/hyprland.lua').read_text()
        base = str(stage / 'files/hypr') + '/'
        rewritten = original.replace('os.getenv("HOME") .. "/.config/hypr/"', json.dumps(base, ensure_ascii=False))
        need(rewritten != original, 'Entrypoint cannot be isolated for validation')
        isolated = stage / 'verify.lua'
        atomic(isolated, rewritten.encode())
        help_text = run(['Hyprland', '--help']).stdout
        need('--verify-config' in help_text, 'Installed Hyprland lacks --verify-config')
        runtime = safe(stage, 'verify-runtime')
        runtime.mkdir(mode=0o700, exist_ok=True)
        validation_env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime))
        for name in ('WAYLAND_DISPLAY', 'HYPRLAND_INSTANCE_SIGNATURE', 'DBUS_SESSION_BUS_ADDRESS'):
            validation_env.pop(name, None)
        result = run(['Hyprland', '--verify-config', '--config', str(isolated)], check=False, env=validation_env)
        # Exit status and parser output both matter. Runtime configerrors is separate.
        if result.returncode or re.search(r'(config error|error at|config parsing error)', result.stdout + result.stderr, re.I):
            raise ConfigFailure('Staged Hyprland validation failed: ' + result.stdout + result.stderr)
        return ['Staged checksums, JSON, Lua syntax, Hyprland --verify-config passed', 'Other component structural checks only; semantic acceptance requires live component review']

    def backup(self, names, previous, request):
        ident = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%f') + '-' + uuid.uuid4().hex[:12]
        directory = safe(self.state, 'backups/' + ident)
        directory.mkdir(parents=True, mode=0o700)
        before = {}
        for name in names:
            path = safe(self.config, name)
            if path.exists():
                need(path.is_file(), 'Cannot back up non-file')
                data = path.read_bytes()
                atomic(safe(directory, 'files/' + name), data, stat.S_IMODE(path.stat().st_mode))
                before[name] = dict(sha256=hashlib.sha256(data).hexdigest(), mode=stat.S_IMODE(path.stat().st_mode))
            else:
                before[name] = None
        metadata = dict(id=ident, timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(), target=request.get('target', 'local'), profile=request.get('profile', 'vm'), git=request.get('git'), previous=previous, before=before, status='ready', after=request.get('after', {}))
        save(directory / 'metadata.json', metadata)
        return directory, metadata

    def restore(self, directory, metadata):
        # Verify the entire backup before modifying any destination.
        previous_files = metadata['previous']['manifest']['files']
        owned = dict(previous_files)
        owned.update({k: v for k, v in metadata.get('after', {}).items() if v})
        validate_manifest(dict(schema=1, profile=metadata['profile'], files=owned))
        for name, entry in metadata['before'].items():
            safe(self.config, name)
            need(name in metadata['previous']['manifest']['files'] or name in metadata.get('after', {}), 'Backup contains an unowned destination')
            if entry:
                need(digest(safe(directory, 'files/' + name)) == entry['sha256'], 'Corrupted backup')
        for name, entry in metadata['before'].items():
            path = safe(self.config, name)
            if entry:
                atomic(path, safe(directory, 'files/' + name).read_bytes(), entry['mode'])
            elif path.exists():
                need(path.is_file(), 'Refusing to remove non-file')
                path.unlink()
        save(safe(self.state, 'current.json'), metadata['previous'])

    def pending(self):
        return [p for p in self.backups() if load(p / 'metadata.json')['status'] in ('applying', 'restoring', 'restore-failed')]

    def backups(self):
        base = safe(self.state, 'backups')
        if not base.exists():
            return []
        return sorted([p for p in base.iterdir() if not p.is_symlink() and p.is_dir() and (p / 'metadata.json').is_file()], reverse=True)

    def apply(self, request):
        with self.lock():
            need(not self.pending(), 'Interrupted transaction found; run rollback before deploying')
            stage = safe(self.state, rel(request['stage']))
            need(request['stage'].startswith('staging/'), 'Unapproved stage')
            manifest = validate_manifest(load(safe(stage, 'manifest.json')))
            try:
                version = self.compatible()
                messages = self.staged_validation(stage, manifest)
                changes = self.plan(manifest)
            except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as error:
                save(safe(stage, 'failure.json'), dict(timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(), phase='pre-apply-validation', error=str(error)))
                raise
            if not changes:
                shutil.rmtree(stage)
                return dict(changes={}, messages=['No managed file changes'], version=version)
            previous = self.previous()
            directory, metadata = self.backup(changes, previous, dict(request, after={n: manifest['files'].get(n) for n in changes}))
            metadata.update(after={n: manifest['files'].get(n) for n in changes}, status='applying', version=version, messages=messages)
            save(directory / 'metadata.json', metadata)
            record(directory, 'INFO', f'Applying {len(changes)} managed changes; preimage backup complete')
            components = {manifest['files'].get(n, previous['manifest']['files'].get(n))['component'] for n in changes}
            try:
                for name, operation in changes.items():
                    path = safe(self.config, name)
                    if operation == 'delete':
                        if path.exists():
                            path.unlink()
                    else:
                        entry = manifest['files'][name]
                        atomic(path, safe(stage / 'files', name).read_bytes(), entry['mode'])
                record(directory, 'INFO', 'Managed files applied; checking affected runtime components')
                messages += reload_components(components, request.get('instance', ''))
                for name, entry in manifest['files'].items():
                    need(digest(safe(self.config, name)) == entry['sha256'], 'Post-deployment checksum failure')
                save(safe(self.state, 'current.json'), dict(id=metadata['id'], manifest=manifest))
                metadata['status'] = 'success'
                metadata['messages'] = messages
                record(directory, 'SUCCESS', 'Checksums verified and deployment state published')
            except Exception as error:
                metadata['error'] = str(error)
                record(directory, 'ERROR', str(error))
                if isinstance(error, ConfigFailure):
                    try:
                        self.restore(directory, metadata)
                        metadata['status'] = 'auto-restored'
                        metadata['recovery_reload'] = reload_components(components, request.get('instance', ''))
                    except Exception as restore_error:
                        metadata.update(status='restore-failed', recovery_error=str(restore_error))
                # Other failures retain applying journal for explicit, deterministic recovery.
                save(directory / 'metadata.json', metadata)
                raise
            save(directory / 'metadata.json', metadata)
            keep = max(1, int(request.get('retain', 10)))
            successful = [p for p in self.backups() if load(p / 'metadata.json')['status'] == 'success']
            for old in successful[keep:]:
                shutil.rmtree(old)
            shutil.rmtree(stage)
            return dict(id=metadata['id'], changes=changes, messages=messages, version=version)

    def rollback(self, request):
        with self.lock():
            backups = self.backups()
            selected = request.get('backup', 'latest')
            need(selected == 'latest' or re.fullmatch(r'[0-9]{8}T[0-9]{6}(?:\.[0-9]{6})?-[a-f0-9]{12}', selected), 'Invalid backup ID')
            candidates = []
            for directory in backups:
                meta = load(directory / 'metadata.json')
                if meta['status'] in ('ready', 'applying', 'restoring', 'restore-failed', 'success') and (selected == 'latest' or directory.name == selected):
                    candidates.append((directory, meta))
            need(candidates, 'No restorable backup')
            directory, metadata = candidates[0]
            # Never discard newer/unrelated state by restoring a non-head transaction.
            current = self.previous()
            need(current['id'] in (metadata['id'], metadata['previous']['id']), 'Backup does not belong to the current transaction chain')
            need(metadata['status'] != 'success' or current['id'] == metadata['id'], 'Only the current deployment can be rolled back; restore successive heads')
            for name, after in metadata.get('after', {}).items():
                actual = digest(safe(self.config, name))
                before = metadata['before'][name]
                allowed = {after['sha256'] if after else None}
                if metadata['status'] != 'success':
                    allowed.add(before['sha256'] if before else None)
                need(actual in allowed, f'File changed since deployment: {name}; manual recovery required')
            metadata['status'] = 'restoring'
            save(directory / 'metadata.json', metadata)
            try:
                self.restore(directory, metadata)
            except Exception as error:
                metadata.update(status='restore-failed', recovery_error=str(error))
                save(directory / 'metadata.json', metadata)
                raise
            metadata['status'] = 'restored'
            record(directory, 'SUCCESS', 'Managed preimages restored; runtime reload follows')
            save(directory / 'metadata.json', metadata)
            components = {metadata['previous']['manifest']['files'][n]['component'] for n in metadata['before'] if n in metadata['previous']['manifest']['files']}
            components.update(v['component'] for v in metadata.get('after', {}).values() if v)
            return dict(id=metadata['id'], messages=['Backup restored; created files removed'] + reload_components(components, request.get('instance', '')))

    def dispatch(self, request):
        action = request['action']
        if action == 'plan':
            changes = self.plan(request['manifest'])
            old = self.previous()['manifest']['files']
            components = sorted({request['manifest']['files'].get(n, old.get(n))['component'] for n in changes})
            return dict(changes=changes, components=components, messages=['Read-only plan; no staging, backup, lock or reload performed'])
        if action == 'prepare':
            prefix = rel(request.get('staging', 'staging'))
            need(prefix == 'staging' or prefix.startswith('staging/'), 'Unapproved staging root')
            relative = prefix + '/' + uuid.uuid4().hex
            stage = safe(self.state, relative)
            stage.mkdir(parents=True, mode=0o700)
            return dict(stage=relative, path=str(stage))
        if action == 'apply':
            return self.apply(request)
        if action == 'rollback':
            return self.rollback(request)
        if action == 'backups':
            return [dict(id=p.name, status=load(p / 'metadata.json')['status']) for p in self.backups()]
        if action == 'ensure':
            need(set(request['components']) <= {'waybar', 'mako', 'hyprpaper'}, 'Invalid background component')
            with self.lock():
                need(not self.pending(), 'Recover interrupted deployment before starting components')
                need(self.previous()['id'], 'Deploy managed configuration before starting components')
                return dict(messages=reload_components(request['components'], request.get('instance', ''), only_missing=True))
        if action == 'reload':
            need(set(request['components']) <= set(COMPONENT_PATHS), 'Unknown component')
            with self.lock():
                return dict(messages=reload_components(request['components'], request.get('instance', '')))
        if action == 'display':
            env, description = session(request.get('instance', ''))
            monitors = json.loads(run(['hyprctl', '-j', 'monitors'], env=env).stdout) if env else []
            need(isinstance(monitors, list), 'Unexpected hyprctl monitor response')
            fields = ('name', 'width', 'height', 'refreshRate', 'scale', 'availableModes')
            return dict(session=description, monitors=[{name: monitor[name] for name in fields if name in monitor} for monitor in monitors])
        if action in ('status', 'logs'):
            env, description = session(request.get('instance', ''))
            result = dict(deployment=self.previous()['id'], session=description, free_bytes=shutil.disk_usage(self.home).free)
            result['versions'] = {}
            for binary in ('Hyprland', 'waybar', 'kitty', 'wofi', 'mako', 'hyprpaper', 'hyprlock', 'hypridle'):
                result['versions'][binary] = run([binary, '--version'], check=False).stdout.strip() if shutil.which(binary) else 'missing'
            result['packages'] = run(['pacman', '-Q', *request.get('packages', list(COMPONENT_PATHS)[:-1])], check=False).stdout if shutil.which('pacman') else 'pacman unavailable'
            result['processes'] = {name: len(processes(name, env)) for name in COMPONENT_PATHS if name != 'environment'} if env else {}
            if action == 'logs':
                result['transactions'] = [load(p / 'metadata.json') for p in self.backups()[:5]]
                result['events'] = {p.name: [json.loads(line) for line in safe(p, 'events.jsonl').read_text().splitlines()] for p in self.backups()[:5] if safe(p, 'events.jsonl').exists()}
                result['configerrors'] = run(['hyprctl', '-j', 'configerrors'], env=env).stdout if env else 'skipped'
            return result
        if action == 'screenshot':
            env, description = session(request.get('instance', ''))
            need(env is not None, description)
            image = subprocess.run(['grim', '-'], env=env, capture_output=True, timeout=30, check=True).stdout
            return dict(png=base64.b64encode(image).decode())
        raise ValueError('Unknown action')


def main():
    try:
        need(os.getuid() != 0, 'Never run target operations as root')
        os.umask(0o077)
        request = json.load(sys.stdin)
        print(json.dumps(Worker().dispatch(request)))
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(json.dumps({'error': str(error)}))
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
