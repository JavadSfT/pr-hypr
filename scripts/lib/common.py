"""Pure parsing, ownership and generation helpers; Python >= 3.10, stdlib only."""
import datetime
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z')
PACKAGE = re.compile(r'[a-z0-9][a-z0-9@+_.-]*\Z')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def log(level, message):
    if level == 'DEBUG' and not os.environ.get('VERBOSE'):
        return
    color = '\033[32m' if level == 'SUCCESS' else '\033[33m'
    if not sys.stderr.isatty() or 'NO_COLOR' in os.environ:
        color = ''
    reset = '\033[0m' if color else ''
    print(f'{color}[{datetime.datetime.now().astimezone().isoformat(timespec="seconds")}] [{level}] {message}{reset}', file=sys.stderr, flush=True)


def relative(value):
    p = PurePosixPath(value)
    require(bool(value) and not p.is_absolute() and all(x not in ('', '.', '..') for x in value.split('/')), f'Unsafe relative path: {value}')
    require(re.fullmatch(r'[A-Za-z0-9_./-]+', value), f'Unsupported path characters: {value}')
    return value


def validate_display_mode(profile, mode):
    require(not mode or (profile == 'vm' and re.fullmatch(r'[1-9][0-9]{2,4}x[1-9][0-9]{2,4}(?:@[1-9][0-9]{0,2}(?:\.[0-9]{1,3})?)?', mode)),
            'VM_DISPLAY_MODE requires PROFILE=vm and a WIDTHxHEIGHT or WIDTHxHEIGHT@HZ mode')


def target(name, root=ROOT):
    if name is not None:
        require(NAME.fullmatch(name or ''), 'Set TARGET or pass --target with a valid target name')
    path = root / '.env' if name is None else root / 'targets' / (name + '.conf')
    if name is not None and not path.exists() and not path.is_symlink():
        path = root / '.env'
    require(path.is_file() and not path.is_symlink(), f'Missing local target settings: {path}; copy .env.example to .env or configure targets/<name>.conf')
    allowed = {'TARGET_NAME', 'SSH_HOST', 'SSH_PORT', 'SSH_USER', 'SSH_IDENTITY', 'PROFILE', 'STAGING_DIR', 'INSTANCE', 'RETAIN_BACKUPS', 'VM_DISPLAY_MODE'}
    d = dict(SSH_PORT='22', SSH_USER='', SSH_IDENTITY='', PROFILE='vm', STAGING_DIR='staging', INSTANCE='', RETAIN_BACKUPS='10', VM_DISPLAY_MODE='')
    seen = set()
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        key, sep, value = line.partition('=')
        require(sep and key in allowed and key not in seen, f'Invalid/duplicate key on line {number}')
        require(value == value.strip() and not any(c in value for c in '\n\r\x00\t\'"`$;|&<>\\'), f'Unsafe value on line {number}')
        d[key] = value
        seen.add(key)
    if name is None:
        name = d.get('TARGET_NAME')
        require(NAME.fullmatch(name or ''), 'Invalid TARGET_NAME in .env')
    require(d.get('TARGET_NAME') == name, 'TARGET_NAME must match the selected target')
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.:-]*', d.get('SSH_HOST', '')), 'Invalid SSH_HOST')
    require(not d['SSH_USER'] or re.fullmatch(r'[a-z_][a-z0-9_-]*', d['SSH_USER']), 'Invalid SSH_USER')
    require(d['SSH_USER'] != 'root', 'Root targets are forbidden')
    require(d['SSH_PORT'].isdigit() and 1 <= int(d['SSH_PORT']) <= 65535, 'Invalid SSH_PORT')
    require(d['PROFILE'] in ('vm', 'workstation'), 'Invalid PROFILE')
    validate_display_mode(d['PROFILE'], d['VM_DISPLAY_MODE'])
    relative(d['STAGING_DIR'])
    require(d['STAGING_DIR'].split('/')[0] == 'staging', 'STAGING_DIR must be staging or a child of staging')
    require(not d['INSTANCE'] or re.fullmatch(r'[A-Za-z0-9_-]+', d['INSTANCE']), 'Invalid INSTANCE')
    require(d['RETAIN_BACKUPS'].isdigit() and 1 <= int(d['RETAIN_BACKUPS']) <= 1000, 'Invalid retention')
    if d['SSH_IDENTITY']:
        require(d['SSH_IDENTITY'].startswith('/') and re.fullmatch(r'[A-Za-z0-9_./-]+', d['SSH_IDENTITY']), 'Identity must be an absolute path reference')
    return d


def ssh_args(t):
    args = ['ssh', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=8', '-o', 'ServerAliveInterval=10', '-o', 'ServerAliveCountMax=2', '-p', t['SSH_PORT']]
    if t['SSH_IDENTITY']:
        args += ['-i', t['SSH_IDENTITY']]
    if os.environ.get('HYPR_SSH_CONTROL_PATH'):
        args += ['-S', os.environ['HYPR_SSH_CONTROL_PATH']]
    return args


def packages(path):
    result = []
    for line in path.read_text().splitlines():
        line = line.split('#', 1)[0].strip()
        if line:
            require(PACKAGE.fullmatch(line), f'Invalid package in {path}: {line}')
            require(line not in result, f'Duplicate package in {path}: {line}')
            result.append(line)
    return result


def registry(root=ROOT):
    return json.loads((root / 'scripts/lib/components.json').read_text())


def generated(root=ROOT, render_lua=False):
    require(not (root / 'themes/default/theme.conf').is_symlink(), 'Theme source symlink rejected')
    tokens = json.loads((root / 'themes/default/theme.conf').read_text())
    colors = 'background surface elevated_surface foreground muted_foreground primary_accent secondary_accent warning error success border active_border inactive_border'.split()
    require(set(tokens) == set(colors + ['opacity', 'corner_radius', 'font_family', 'font_size']), 'Theme token set mismatch')
    for c in colors:
        require(re.fullmatch(r'#[0-9a-fA-F]{6}', tokens[c]), f'Invalid color: {c}')
    require(isinstance(tokens['opacity'], (int, float)) and 0 < tokens['opacity'] <= 1, 'Invalid opacity')
    require(isinstance(tokens['corner_radius'], int) and 0 <= tokens['corner_radius'] <= 30, 'Invalid radius')
    require(isinstance(tokens['font_size'], int) and 6 <= tokens['font_size'] <= 40, 'Invalid font size')
    require(re.fullmatch(r'[A-Za-z0-9 -]+', tokens['font_family']), 'Invalid font family')
    values = {k: str(v) for k, v in tokens.items()}
    values.update({k + '_hex': tokens[k][1:] for k in colors})
    result = {}
    for p in (root / 'config').rglob('*.in'):
        require(not p.is_symlink() and not p.with_suffix('').is_symlink(), f'Symlink template/output: {p}')
        def replace(m):
            require(m[1] in values, f'Unknown token: {m[1]}')
            return values[m[1]]
        result[p.with_suffix('')] = re.sub(r'@([a-z_]+)@', replace, p.read_text())
    # Cache provenance permits read-only checks without executing configuration code
    # or requiring Lua on hosts that only deploy already-generated artifacts.
    driver = root / 'scripts/lib/render-component.lua'
    for component in ('hyprpaper', 'hypridle', 'hyprlock'):
        source = root / 'config' / component / (component + '.lua')
        output = source.with_suffix('.conf')
        require(source.is_file() and not source.is_symlink() and not output.is_symlink(), f'Invalid Lua source/output: {source}')
        stamp = dict(source=hashlib.sha256(source.read_bytes()).hexdigest(),
                     generator=hashlib.sha256(driver.read_bytes()).hexdigest(),
                     theme=hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest())
        if render_lua:
            interpreter = next((shutil.which(name) for name in (os.environ.get('LUA', ''), 'lua5.4', 'lua5.3', 'lua') if name and shutil.which(name)), None)
            require(interpreter, 'Lua 5.3+ is required for generation; Ubuntu: sudo apt install lua5.4 (or set LUA=/path/to/lua)')
            tokens = 'return {' + ','.join('[' + json.dumps(k) + ']=' + json.dumps(v) for k, v in sorted(values.items())) + '}'
            process = subprocess.run([interpreter, str(driver), str(source)], input=tokens, text=True, capture_output=True, timeout=5)
            require(process.returncode == 0, f'Lua generation failed for {source}: {process.stderr.strip()}')
            body = process.stdout
            if not body.endswith('\n'):
                body += '\n'
            require('\x00' not in body, f'NUL in generated output: {source}')
            stamp['output'] = hashlib.sha256(body.encode()).hexdigest()
            result[output] = '# Generated from ' + source.name + '; edit Lua and run make theme.\n# generation: ' + json.dumps(stamp, sort_keys=True) + '\n' + body
        else:
            require(output.is_file(), f'Missing generated file: {output}; run make theme')
            lines = output.read_text().split('\n', 2)
            require(len(lines) == 3 and lines[1].startswith('# generation: '), f'Stale generated file: {output}; run make theme')
            try:
                recorded = json.loads(lines[1][len('# generation: '):])
            except ValueError as error:
                raise ValueError(f'Invalid generation metadata: {output}; run make theme') from error
            stamp['output'] = hashlib.sha256(lines[2].encode()).hexdigest()
            require(recorded == stamp, f'Stale generated file: {output}; run make theme')
            result[output] = output.read_text()
    return result


def build(profile, root=ROOT, *, display_mode=''):
    require(profile in ('vm', 'workstation'), 'Invalid profile')
    validate_display_mode(profile, display_mode)
    files, entries = {}, {}
    for component, spec in registry(root).items():
        relative(spec['source']); relative(spec['destination'])
        source = root / spec['source']
        require(source.is_dir() and not source.is_symlink(), f'Missing source: {source}')
        for p in sorted(source.rglob('*')):
            require(not p.is_symlink(), f'Symlinks are not supported: {p}')
            if component in ('hyprpaper', 'hypridle', 'hyprlock') and p.suffix == '.lua':
                continue
            if p.is_dir() or p.suffix == '.in' or p.name.endswith(('~', '.swp', '.tmp')) or p.name.startswith('.'):
                continue
            require(p.is_file(), f'Not a regular file: {p}')
            dest = spec['destination'] + '/' + p.relative_to(source).as_posix()
            relative(dest)
            require(dest not in entries, f'Duplicate destination: {dest}')
            data = p.read_bytes()
            files[dest] = data
            entries[dest] = dict(component=component, sha256=hashlib.sha256(data).hexdigest(), mode=p.stat().st_mode & 0o777 & ~0o022)
        for asset, dest in spec.get('assets', {}).items():
            relative(asset); relative(dest)
            path = root / asset
            require(asset.startswith('assets/') and not any(part.is_symlink() for part in (path, *path.parents) if part != root), 'Unsafe asset source')
            require(path.is_file() and dest.startswith(spec['destination'] + '/') and dest not in entries, 'Invalid asset destination')
            data = path.read_bytes()
            files[dest] = data
            entries[dest] = dict(component=component, sha256=hashlib.sha256(data).hexdigest(), mode=0o644)
    backend_path = root / 'profiles' / profile / 'wallpaper.backend'
    require(not backend_path.is_symlink(), 'Wallpaper backend source symlink rejected')
    backend = backend_path.read_text().strip()
    require(backend in ('swaybg', 'hyprpaper'), 'Unsupported wallpaper backend')
    data = (backend + '\n').encode()
    files['hyprpaper/backend'] = data
    entries['hyprpaper/backend'] = dict(component='hyprpaper', sha256=hashlib.sha256(data).hexdigest(), mode=0o644)
    profile_path = root / 'profiles' / profile / 'profile.lua'
    require(not profile_path.is_symlink() and not profile_path.parent.is_symlink(), 'Profile symlinks are not supported')
    data = profile_path.read_bytes()
    if display_mode:
        data += ('\n-- Display mode from local deployment settings.\n'
                 f'hl.monitor({{ output = "", mode = "{display_mode}", position = "auto", scale = 1 }})\n').encode()
    files['hypr/profile.lua'] = data
    entries['hypr/profile.lua'] = dict(component='hyprland', sha256=hashlib.sha256(data).hexdigest(), mode=0o644)
    return dict(schema=1, profile=profile, files=entries, registry=registry(root)), files


def command(args, **kw):
    return subprocess.run(args, check=True, text=True, timeout=kw.pop('timeout', 30), **kw)
