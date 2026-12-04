#!/usr/bin/env python3
"""Host CLI: orchestration only; mutations on the target go through target_agent."""
import argparse
import ast
import base64
from contextlib import contextmanager, nullcontext
import hashlib
import importlib.util
import json
import os
import random
import re
from pathlib import Path
import selectors
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import termios
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent / 'lib'))
from common import ROOT, build, command, generated, log, packages, registry, require, ssh_args, target
from provision import install_packages, sudo_session
from theme import message_catalog, native_messages, theme_directory, theme_tokens, wallpaper_source

AGENT = ROOT / 'scripts/deploy/target_agent.py'


def ssh_failure(stderr):
    diagnostic = stderr.lower()
    for marker, message in (
        ('bad owner or permissions', 'OpenSSH rejected the ownership or permissions of an SSH configuration file'),
        ('host key verification failed', 'SSH host key verification failed; verify the fingerprint at the guest console'),
        ('remote host identification has changed', 'SSH host key changed; verify the fingerprint at the guest console'),
        ('permission denied', 'SSH authentication failed; run make deploy for an interactive one-time sync or make dev to watch'),
        ('connection refused', 'SSH connection refused; check sshd and the VM network or port forwarding'),
        ('could not resolve hostname', 'SSH could not resolve the hostname; check the local target settings'),
        ('connection timed out', 'SSH connection timed out; check the VM network or port forwarding'),
    ):
        if marker in diagnostic:
            return message
    return 'SSH disconnected or unavailable'


def remote(t, action, **data):
    destination = (t['SSH_USER'] + '@' if t['SSH_USER'] else '') + t['SSH_HOST']
    request = dict(action=action, instance=t['INSTANCE'], target=t['TARGET_NAME'], profile=t['PROFILE'], retain=int(t['RETAIN_BACKUPS']), **data)
    unknown = '; remote outcome unknown. Inspect status/logs before retrying.'
    try:
        process = subprocess.run(ssh_args(t) + ['--', destination, 'python3 -c ' + shlex.quote(AGENT.read_text())], input=json.dumps(request), text=True, capture_output=True, timeout=180)
    except subprocess.TimeoutExpired as error:
        raise ConnectionError(f'SSH {action} timed out' + (unknown if action in ('apply', 'rollback', 'reload', 'ensure') else '')) from error
    if process.returncode == 255:
        message = f'SSH {action}: ' + ssh_failure(process.stderr)
        if action in ('apply', 'rollback', 'reload', 'ensure'):
            message += unknown
        elif action in ('plan', 'prepare'):
            message += '; live apply was not started.'
        raise ConnectionError(message)
    require(process.returncode == 0, 'Remote failure: ' + process.stdout.strip() + ' ' + process.stderr.strip())
    response = json.loads(process.stdout)
    require(not isinstance(response, dict) or 'error' not in response, str(response))
    return response


def output(value):
    print(json.dumps(value, indent=2))


def load_agent(root=ROOT):
    spec = importlib.util.spec_from_file_location('deployment_agent', root / 'scripts/deploy/target_agent.py')
    agent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(agent)
    return agent


def check(root=ROOT):
    for path, content in generated(root).items():
        require(path.is_file() and path.read_text() == content, f'Stale generated file: {path}; run make theme')
    # A pending license choice must not block configuration deployment.
    required = ['AGENTS.md', 'README.md', 'Makefile', 'docs/compatibility.md']
    for name in required:
        require((root / name).is_file(), 'Missing metadata: ' + name)
    all_packages = set()
    for path in sorted((root / 'packages').rglob('*.txt')):
        entries = packages(path)
        require(not all_packages.intersection(entries), f'Cross-manifest package duplicates: {path}')
        all_packages.update(entries)
    for name, spec in registry(root).items():
        require(set(spec) - {'assets', 'profile_dependencies'} == {'source','destination','dependencies','reload','restart','validation','health','graphical','theme'}, f'Registry fields: {name}')
        require(set(spec['dependencies']) <= all_packages, f'Undeclared dependencies: {name}')
        for profile_packages in spec.get('profile_dependencies', {}).values():
            require(set(profile_packages) <= all_packages, f'Undeclared profile dependencies: {name}')
    agent = load_agent(root)
    for profile in ('vm', 'workstation'):
        manifest, files = build(profile, root)
        agent.validate_manifest(manifest)
        for name, data in files.items():
            agent.structural(name, data)
        require(files, 'No deployable files')
    for path in (root / 'scripts').rglob('*.py'):
        ast.parse(path.read_text(), filename=str(path))
    for path in (root / 'config').rglob('*.jsonc'):
        raise ValueError(f'JSONC is not supported by this baseline; use strict JSON: {path}')
    for path in (root / 'config').rglob('*.json'):
        json.loads(path.read_text())
    for path in [*root.rglob('*.sh'), root / 'packaging/system-ui/PKGBUILD']:
        command(['bash', '-n', str(path)])
    for name in ('hyprland-config','desktop-components','theme-development','arch-dependencies','remote-deployment','desktop-debugging'):
        text = (root / '.agents/skills' / name / 'SKILL.md').read_text()
        require(text.startswith('---\nname: ' + name + '\ndescription: ') and '\n---\n' in text[4:], 'Invalid skill frontmatter')
    if shutil.which('luac'):
        for path in list((root / 'config').rglob('*.lua')) + list((root / 'profiles').rglob('*.lua')):
            command(['luac', '-p', str(path)])
    else:
        log('WARN', 'luac unavailable locally; Lua syntax check deferred to target staging')
    log('SUCCESS', 'Local structural validation passed; component semantic checks require target binaries')


def lint(format_only=False):
    scripts = [str(p) for p in ROOT.rglob('*.sh')]
    tool = 'shfmt' if format_only else 'shellcheck'
    require(shutil.which(tool), f'{tool} missing; Ubuntu: sudo apt install {tool}')
    command([tool, '-d' if format_only else '--external-sources', *scripts], cwd=ROOT)


def sync(t, dry=False):
    check()
    log('INFO', 'Checking target and comparing managed files')
    manifest, files = build(t['PROFILE'], display_mode=t['VM_DISPLAY_MODE'])
    preview = remote(t, 'plan', manifest=manifest)
    output(preview)
    if dry:
        return
    if not preview['changes']:
        log('INFO', 'Managed files are current; checking desktop services')
        output(remote(t, 'ensure', components=['waybar', 'mako', 'hyprpaper']))
        return
    log('INFO', f"Preparing staged transfer for {len(preview['changes'])} changed paths")
    prepared = remote(t, 'prepare', staging=t['STAGING_DIR'])
    require(prepared['stage'].startswith(t['STAGING_DIR'] + '/'), 'Unexpected staging response')
    require(prepared['path'].endswith('/hypr-framework/' + prepared['stage']) and prepared['path'].startswith('/'), 'Unexpected remote path')
    try:
        with tempfile.TemporaryDirectory(prefix='hypr-stage-') as name:
            directory = Path(name)
            (directory / 'manifest.json').write_text(json.dumps(manifest))
            for dest, data in files.items():
                path = directory / 'files' / dest
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                path.chmod(manifest['files'][dest]['mode'])
            transport = shlex.join(ssh_args(t))
            rsync_host = ('[' + t['SSH_HOST'] + ']') if ':' in t['SSH_HOST'] else t['SSH_HOST']
            rsync_destination = (t['SSH_USER'] + '@' if t['SSH_USER'] else '') + rsync_host
            try:
                command(['rsync', '-rpt', '--timeout=30', '--protect-args', '-e', transport, '--', str(directory) + '/', rsync_destination + ':' + prepared['path'] + '/'], timeout=180)
            except subprocess.TimeoutExpired as error:
                raise ConnectionError('rsync transfer timed out; live apply was not started') from error
            except subprocess.CalledProcessError as error:
                if error.returncode in (10, 12, 30, 35, 255):
                    raise ConnectionError('rsync transport failure; live apply was not started') from error
                raise
        head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True, capture_output=True)
        commit = head.stdout.strip() if head.returncode == 0 else None
        status = subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT, capture_output=True, text=True)
        dirty = bool(status.stdout) if status.returncode == 0 else None
        log('INFO', 'Validating staged files, applying managed changes and reloading affected components')
        result = remote(t, 'apply', stage=prepared['stage'], git=dict(commit=commit, dirty=dirty))
        output(result)
        log('SUCCESS', 'Managed deployment completed; inspect runtime messages for skipped checks')
    except Exception:
        log('ERROR', 'Deployment interrupted/failed. Staging and transaction diagnostics retained remotely; inspect make logs and make backups.')
        raise


def doctor(name):
    failures = []
    osrelease = Path('/etc/os-release').read_text()
    print('Host:', next((s for s in osrelease.splitlines() if s.startswith('PRETTY_NAME=')), 'unknown'))
    print('Repository writable:', os.access(ROOT, os.W_OK))
    if not os.access(ROOT, os.W_OK):
        failures.append('repository permissions')
    for tool in ('bash', 'git', 'ssh', 'rsync', 'inotifywait', 'make', 'shellcheck', 'python3'):
        found = shutil.which(tool)
        print(f'{tool}: {found or "MISSING"}')
        if not found:
            failures.append(tool)
    print('Lua for generation (optional for checked-in artifacts):', next((shutil.which(name) for name in ('lua5.4', 'lua5.3', 'lua') if shutil.which(name)), 'missing; sudo apt install lua5.4'))
    print('Optional shfmt:', shutil.which('shfmt') or 'missing')
    print('Ubuntu installation: sudo apt update && sudo apt install bash git openssh-client rsync inotify-tools make shellcheck shfmt python3')
    if 'ID=ubuntu' not in osrelease:
        log('WARN', 'Host is not the documented Ubuntu baseline; portable tools can still work')
    if name or (ROOT / '.env').exists():
        output(remote(target(name), 'status', packages=packages(ROOT / 'packages/pacman/desktop.txt')))
    else:
        print('Target not configured/selected; SSH checks skipped. Create .env or select a local target.')
    require(not failures, 'Missing prerequisites: ' + ', '.join(failures))


def fingerprint():
    h = hashlib.sha256()
    for directory in ('config','profiles','themes','packages','assets'):
        for path in sorted((ROOT / directory).rglob('*')):
            if path.is_file() and not path.is_symlink() and not any(p.startswith('.') for p in path.relative_to(ROOT).parts) and not path.name.endswith(('~','.swp','.tmp','.log')):
                h.update(str(path.relative_to(ROOT)).encode()); h.update(path.read_bytes())
    h.update((ROOT / 'scripts/lib/components.json').read_bytes())
    return h.hexdigest()


def write_generated(only_stale=False, outputs=None):
    if outputs is None:
        if only_stale:
            try:
                outputs = generated()
            except ValueError:
                outputs = generated(render_lua=True)
        else:
            outputs = generated(render_lua=True)
    agent = load_agent()
    for path, content in outputs.items():
        if not path.exists() or path.read_text() != content:
            mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
            agent.atomic(path, content.encode(), mode)
            log('INFO', 'GENERATE ' + str(path.relative_to(ROOT)))


def theme_command(operation, name):
    name = name or 'void'
    theme_directory(ROOT, name)
    if operation == 'list':
        output(dict(active=name, themes=[name]))
    elif operation == 'info':
        output(dict(name=name, active=True, tokens=theme_tokens(ROOT, name),
                    messages={key: len(entries) for key, entries in message_catalog(ROOT, name).items()}))
    elif operation == 'preview':
        agent = load_agent()
        catalog = message_catalog(ROOT, name)
        native = native_messages(catalog)
        wallpaper = wallpaper_source(ROOT).read_bytes()
        agent.structural('wallpaper.png', wallpaper)
        data = json.dumps(dict(
            tokens=theme_tokens(ROOT, name),
            messages=dict(terminal=next(iter(catalog['terminal']), ''),
                          lock=native['lock_message'], launcher=native['launcher_message'],
                          boot=native['boot_message'], login=native['login_message'],
                          notification=next(iter(catalog['notification']), ''),
                          logout=next(iter(catalog['logout']), '')),
            wallpaper='data:image/png;base64,' + base64.b64encode(wallpaper).decode('ascii'),
        )).replace('<', r'\u003c')
        html = (ROOT / 'scripts/lib/theme-preview.html').read_text(encoding='utf-8').replace('@data@', data)
        directory = ROOT / 'output'
        require(not directory.is_symlink(), 'Preview output directory symlink rejected')
        directory.mkdir(exist_ok=True, mode=0o700)
        path = directory / 'theme-preview.html'
        require(not path.is_symlink(), 'Preview output symlink rejected')
        agent.atomic(path, html.encode(), 0o600)
        print(path)
    else:
        outputs = generated(render_lua=True)
        agent = load_agent()
        agent.structural('wallpaper.png', wallpaper_source(ROOT).read_bytes())
        for component in registry().values():
            source = ROOT / component['source']
            for path, content in outputs.items():
                if path.is_relative_to(source):
                    destination = component['destination'] + '/' + path.relative_to(source).as_posix()
                    agent.structural(destination, content.encode())
        if operation != 'validate':
            write_generated(outputs=outputs)
        log('SUCCESS', f'Theme {name}: ' + ('validation passed' if operation == 'validate' else 'files regenerated'))


@contextmanager
def shared_ssh(t):
    """Share one interactive SSH connection for the duration of a command."""
    with tempfile.TemporaryDirectory(prefix='hypr-ssh-') as name:
        socket = str(Path(name) / 'control')
        base = ssh_args(t)
        interactive = ['BatchMode=no' if arg == 'BatchMode=yes' else arg for arg in base]
        destination = (t['SSH_USER'] + '@' if t['SSH_USER'] else '') + t['SSH_HOST']
        previous = os.environ.get('HYPR_SSH_CONTROL_PATH')
        control = base + ['-S', socket]
        try:
            log('INFO', 'Opening shared SSH connection; enter your password if requested')
            result = subprocess.run(interactive + ['-M', '-S', socket, '-o', 'ControlPersist=no', '-f', '-N', '--', destination])
            require(result.returncode == 0, 'Could not open the shared SSH connection; see the OpenSSH diagnostic above')
            os.environ['HYPR_SSH_CONTROL_PATH'] = socket
            yield control + ['-O', 'check', '--', destination]
        finally:
            if previous is None:
                os.environ.pop('HYPR_SSH_CONTROL_PATH', None)
            else:
                os.environ['HYPR_SSH_CONTROL_PATH'] = previous
            try:
                result = subprocess.run(control + ['-O', 'exit', '--', destination], capture_output=True, timeout=5)
                if result.returncode and Path(socket).exists():
                    log('WARN', 'Could not close shared SSH connection')
            except (OSError, subprocess.TimeoutExpired):
                log('WARN', 'Could not close shared SSH connection')


def watch(t, debounce, generate=False, ssh_check=None, deployed=None):
    require(0.05 <= debounce <= 10, 'Debounce must be between 0.05 and 10 seconds')
    require(shutil.which('inotifywait'), 'Missing inotify-tools')
    events = subprocess.Popen(['inotifywait', '-m', '-r', '-q', '-e', 'create,modify,delete,move,close_write,attrib', '--format', '%w%f', '--exclude', r'(^|/)(\.[^/]+|output|build|backups|logs)(/|$)|(~|\.swp|\.tmp|\.log)$', *[str(ROOT / d) for d in ('config','profiles','themes','packages','assets')]], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=False)
    selector = selectors.DefaultSelector()
    selector.register(events.stdout, selectors.EVENT_READ)
    os.set_blocking(events.stdout.fileno(), False)
    current, deadline, retry, delay = fingerprint(), time.monotonic(), 0.0, 1.0
    package_hash = hashlib.sha256(b''.join(p.read_bytes() for p in sorted((ROOT / 'packages').rglob('*.txt')))).hexdigest()
    try:
        log('INFO', 'WATCH monitoring managed sources' + ('; initial synchronization queued' if deployed is None else ''))
        while True:
            require(events.poll() is None, 'inotifywait exited; check watch limits and directory permissions')
            for key, _ in selector.select(timeout=0.1):
                data = os.read(key.fileobj.fileno(), 65536).decode(errors='replace')
                if data:
                    log('INFO', 'CHANGE ' + data.strip().replace('\n', ', ')[:300])
                    deadline = time.monotonic() + debounce
            # Reconciliation catches new-directory races, dropped events, and changes
            # made while SSH blocks this loop. Each deployment snapshots source again.
            observed = fingerprint()
            if observed != current:
                current = observed
                deadline = time.monotonic() + debounce
                retry = 0
            now = time.monotonic()
            if current != deployed and now >= deadline and now >= retry:
                pkg = hashlib.sha256(b''.join(p.read_bytes() for p in sorted((ROOT / 'packages').rglob('*.txt')))).hexdigest()
                if pkg != package_hash:
                    log('WARN', 'Dependency manifests changed; installation is a separate explicit command')
                    package_hash = pkg
                snapshot = current
                try:
                    if generate:
                        write_generated(only_stale=True)
                        snapshot = current = fingerprint()
                    sync(t)
                    deployed = snapshot
                    delay = 1.0
                except (ConnectionError, subprocess.TimeoutExpired) as error:
                    if ssh_check and subprocess.run(ssh_check, capture_output=True, timeout=5).returncode:
                        raise ConnectionError(f'{error} Shared SSH connection closed; restart make dev to authenticate again.') from error
                    log('WARN', str(error) + f' Retry in {delay:g}s')
                    retry = time.monotonic() + delay
                    delay = min(delay * 2, 30)
                except (ValueError, RuntimeError, subprocess.SubprocessError, OSError) as error:
                    log('ERROR', str(error) + '; waiting for a source change before retry')
                    deployed = snapshot
    finally:
        selector.close()
        events.terminate()
        try:
            events.wait(timeout=3)
        except subprocess.TimeoutExpired:
            events.kill(); events.wait()
        events.stdout.close(); events.stderr.close()
        log('INFO', 'Watcher stopped; monitor process cleaned up')


def package_plan(profile, args):
    official = packages(ROOT / 'packages/pacman/core.txt') + packages(ROOT / 'packages/pacman/desktop.txt') + packages(ROOT / 'packages/pacman' / (profile + '.txt'))
    aur = []
    if args.with_apps:
        official += packages(ROOT / 'packages/pacman/optional.txt')
        aur += packages(ROOT / 'packages/aur/applications.txt')
    if args.with_development:
        official += packages(ROOT / 'packages/pacman/development.txt')
        aur += packages(ROOT / 'packages/aur/development.txt')
    if args.with_system_ui:
        official += packages(ROOT / 'packages/pacman/system-ui.txt')
    if args.with_aur and aur:
        official = list(dict.fromkeys([*official, 'base-devel', 'git']))
    else:
        aur = []
    return official, aur


def system_ui_bundle(enabled):
    if not enabled:
        return None
    filenames = ('greetd.toml', 'greetd.service.conf', 'pr-hypr-void.plymouth', 'watermark.png',
                 'greeter.sh', 'session.sh', 'pr-hypr-login-check.service', 'pr-hypr-login-check.timer')
    files = {name: (ROOT / 'config/system-ui' / name).read_bytes() for name in filenames}
    files['activate.py'] = (ROOT / 'scripts/lib/system_ui.py').read_bytes()
    hashes = [hashlib.sha256(data).hexdigest() for data in files.values()]
    recipe = (ROOT / 'packaging/system-ui/PKGBUILD').read_text()
    version = hashlib.sha256((recipe + ''.join(hashes)).encode()).hexdigest()[:12]
    recipe = recipe.replace('pkgver=1\n', f'pkgver=1.{version}\n', 1)
    recipe += '\nsha256sums=(' + ' '.join(hashes) + ')\n'
    files['PKGBUILD'] = recipe.encode()
    require(sum(len(data) for data in files.values()) <= 64 * 1024, 'System UI package payload is too large')
    return {name: base64.b64encode(data).decode('ascii') for name, data in files.items()}



def provision_target(t, args, after_provision=None):
    check()
    official, aur = package_plan(t['PROFILE'], args)
    if args.dry_run:
        output(dict(profile=t['PROFILE'], pacman=official, aur=aur, upgrade_required=True,
                    local_package='pr-hypr-void-system-ui' if args.with_system_ui else None,
                    activate_system_ui=args.full_dev, automatic_confirmation=args.yes))
        return
    require(not aur or args.full_dev or args.aur_helper is not None, 'Select an installed helper with --aur-helper yay|paru')
    source = (ROOT / 'scripts/lib/provision.py').read_text()
    startup_token = uuid.uuid4().hex if after_provision else None
    recipe = json.dumps(dict(official=official, aur=aur, helper=args.aur_helper,
                             system_ui=system_ui_bundle(args.with_system_ui), ensure_only=args.full_dev,
                             assume_yes=args.yes, startup_token=startup_token, sudo_authenticated=args.full_dev))
    destination = (t['SSH_USER'] + '@' if t['SSH_USER'] else '') + t['SSH_HOST']
    remote_command = shlex.join(['python3', '-c', source, recipe])
    if args.full_dev:
        bootstrap = shlex.join(['sudo', '-n', 'pacman', '-Syu', '--needed', *(['--noconfirm'] if args.yes else []), *official])
        remote_command = (
            'grep -qx ID=arch /etc/os-release || exit 2; '
            '[ "$(id -u)" -ne 0 ] || { printf \'%s\\n\' \'Run provisioning as a normal user\' >&2; exit 2; }; '
            'sudo -v || exit; '
            '(while sudo -n -v >/dev/null 2>&1; do sleep 30; done) & '
            'pr_hypr_bootstrap_keeper=$!; '
            'trap \'kill "$pr_hypr_bootstrap_keeper" 2>/dev/null; '
            'wait "$pr_hypr_bootstrap_keeper" 2>/dev/null; sudo -k\' EXIT; '
            'trap \'exit 130\' HUP INT TERM; '
            'if ! command -v python3 >/dev/null; then '
            f'{bootstrap} || exit; fi; {remote_command}'
        )
    if after_provision:
        return development_startup(t, remote_command, startup_token, after_provision)
    result = subprocess.run(ssh_args(t) + ['-t', '--', destination, remote_command])
    require(result.returncode == 0, 'Target package provisioning failed; configuration synchronization was not started')


def development_startup(t, remote_command, token, synchronize):
    """Provision and activate on one remote TTY, around the normal managed sync."""
    destination = (t['SSH_USER'] + '@' if t['SSH_USER'] else '') + t['SSH_HOST']
    terminal = sys.stdin.fileno() if sys.stdin.isatty() else None
    original_terminal = termios.tcgetattr(terminal) if terminal is not None else None
    process = subprocess.Popen(ssh_args(t) + ['-t', '--', destination, remote_command], stdout=subprocess.PIPE)
    synchronized, pending = False, b''
    marker = re.compile(rb'PR_HYPR_READY:' + token.encode() + rb':(/tmp/pr-hypr-startup-[A-Za-z0-9_-]+)\r?\n')
    try:
        while chunk := process.stdout.read1(4096):
            # stdin belongs to SSH throughout; this code never reads passwords.
            sys.stdout.buffer.write(chunk)
            sys.stdout.buffer.flush()
            pending = (pending + chunk)[-8192:]
            match = marker.search(pending)
            if match and not synchronized:
                # SSH owns input in raw mode; host sync needs normal output modes.
                ssh_terminal = termios.tcgetattr(terminal) if terminal is not None else None
                if terminal is not None:
                    termios.tcsetattr(terminal, termios.TCSANOW, original_terminal)
                try:
                    synchronize()
                finally:
                    if terminal is not None:
                        termios.tcsetattr(terminal, termios.TCSANOW, ssh_terminal)
                directory = match[1].decode('ascii')
                continuation = (
                    'import os,sys\nfrom pathlib import Path\np=Path(sys.argv[1])\ns=p.stat()\n'
                    'if p.is_symlink() or s.st_uid!=os.getuid() or s.st_mode & 0o077:\n'
                    ' raise SystemExit("Unsafe startup continuation directory")\n'
                    'with (p/"continue.tmp").open("x") as stream:\n stream.write(sys.argv[2])\n'
                    '(p/"continue.tmp").replace(p/"continue")\n'
                )
                command(ssh_args(t) + ['--', destination,
                        shlex.join(['python3', '-c', continuation, directory, token])], stdin=subprocess.DEVNULL)
                synchronized = True
        result = process.wait()
        require(result == 0, 'Target system UI activation failed; watcher was not started' if synchronized
                else 'Target package provisioning failed; configuration synchronization was not started')
        require(synchronized, 'Target did not request managed sync; system UI activation was not attempted')
    finally:
        try:
            process.stdout.close()
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
        finally:
            if terminal is not None:
                termios.tcsetattr(terminal, termios.TCSANOW, original_terminal)



def install(args):
    require(args.profile in ('vm','workstation'), 'Unsupported profile')
    require(1 <= args.retain <= 1000, 'Retention must be between 1 and 1000')
    check()
    official, aur = package_plan(args.profile, args)
    if args.dry_run:
        output(dict(profile=args.profile, config_files=list(build(args.profile)[0]['files']), pacman=[] if args.config_only else official, aur=aur if args.with_aur and not args.config_only else [], upgrade_required=not args.config_only, services='No services are automatically enabled'))
        return
    require(os.getuid() != 0, 'Run installer as a normal user')
    require('ID=arch\n' in Path('/etc/os-release').read_text(), 'Installation supports Arch Linux only; dry-run works on any host')
    if not args.config_only:
        require(args.approve_upgrade, 'Package installation requires --approve-upgrade for a full system upgrade; --yes selects automatic confirmation')
        with sudo_session(run=command) if getattr(args, 'yes', False) else nullcontext():
            install_packages(official, aur, args.aur_helper, system_ui_bundle(args.with_system_ui),
                             run=command, assume_yes=getattr(args, 'yes', False))
    spec = importlib.util.spec_from_file_location('local_agent', AGENT)
    agent = importlib.util.module_from_spec(spec); spec.loader.exec_module(agent)
    worker = agent.Worker()
    stage_info = worker.dispatch(dict(action='prepare', staging='staging'))
    stage = Path(stage_info['path'])
    manifest, files = build(args.profile)
    (stage / 'manifest.json').write_text(json.dumps(manifest))
    for name, data in files.items():
        path = stage / 'files' / name
        path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
    output(worker.apply(dict(stage=stage_info['stage'], profile=args.profile, target='local', retain=args.retain)))


def main():
    parser = argparse.ArgumentParser(description='PR-HYPR desktop framework; see make help')
    parser.add_argument('action', choices=['doctor','check','lint','format-check','test','targets','status','display','dev','sync','plan','reload','backups','rollback','logs','screenshot','theme','message','install','help'])
    parser.add_argument('operation', nargs='?', metavar='operation',
                        help='Theme: list, info, validate, build, preview. Message: category.')
    parser.add_argument('subject', nargs='?', metavar='theme', help='Theme name for info, validate or preview')
    parser.add_argument('--locale', default='en', help='Message language')
    parser.add_argument('--ascii', action='store_true', help='Use the English ASCII message fallback')
    parser.add_argument('--random', action='store_true', help='Select a random message in the category')
    parser.add_argument('--target', default=os.environ.get('TARGET') or os.environ.get('HYPR_TARGET'))
    parser.add_argument('--component', default=os.environ.get('COMPONENT'))
    parser.add_argument('--backup', default=os.environ.get('BACKUP') or 'latest')
    parser.add_argument('--profile', default=os.environ.get('PROFILE') or 'workstation')
    parser.add_argument('--debounce', type=float, default=float(os.environ.get('DEBOUNCE') or '0.4'))
    parser.add_argument('--interactive', action='store_true', help='Authenticate once interactively and share SSH for this command')
    parser.add_argument('--generate', action='store_true', help='Regenerate stale Lua/theme outputs before validation and deployment')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--config-only', action='store_true')
    parser.add_argument('--full-dev', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--provision', action='store_true', help='Install selected packages on the Arch target once before dev sync')
    parser.add_argument('--with-system-ui', action='store_true', help='Include greetd, tuigreet and Plymouth in the package plan')
    parser.add_argument('--with-apps', action='store_true')
    parser.add_argument('--with-development', action='store_true')
    parser.add_argument('--with-aur', action='store_true')
    parser.add_argument('--aur-helper', choices=['yay','paru'])
    parser.add_argument('--approve-upgrade', action='store_true')
    parser.add_argument('--yes', action='store_true', help='Automatically confirm package installs, including AUR builds (default in full dev)')
    parser.add_argument('--verbose', action='store_true', help='Enable DEBUG diagnostics (or set VERBOSE=1)')
    parser.add_argument('--retain', type=int, default=10)
    args = parser.parse_args()
    if args.action not in ('theme', 'message') and args.operation:
        parser.error('This command does not accept additional positional arguments')
    if args.full_dev and args.action != 'dev':
        parser.error('--full-dev is only supported by dev')
    args.full_dev = args.full_dev and not args.config_only
    if args.full_dev:
        args.provision = args.with_apps = args.with_development = args.with_aur = True
        args.with_system_ui = args.approve_upgrade = True
        args.yes = True
    if args.provision and args.action != 'dev':
        parser.error('--provision is only supported by dev')
    if args.action == 'dev' and not args.provision and any((
        args.with_apps, args.with_development, args.with_aur, args.with_system_ui, args.approve_upgrade, args.yes,
    )):
        parser.error('Package options on dev require --provision')
    if args.verbose:
        os.environ['VERBOSE'] = '1'
    if args.action == 'install':
        return install(args)
    if args.action == 'help':
        parser.print_help()
    elif args.action == 'theme':
        operation = args.operation or 'build'
        if operation not in ('list', 'info', 'validate', 'build', 'preview'):
            parser.error('Use theme list, info, validate, build or preview')
        if args.subject and operation in ('list', 'build'):
            parser.error('This operation takes no theme name')
        theme_command(operation, args.subject)
    elif args.action == 'message':
        if not args.operation or args.subject:
            parser.error('Use message CATEGORY')
        name = 'void'
        catalog = message_catalog(ROOT, name, args.locale if not args.ascii else 'en')
        require(args.operation in catalog, f'Unknown message category: {args.operation}')
        entries = catalog[args.operation]
        if args.ascii:
            entries = [entry for entry in entries if entry.isascii()]
        if entries:
            print(random.choice(entries) if args.random else entries[0])
    elif args.action == 'check':
        check()
    elif args.action in ('lint','format-check'):
        lint(args.action == 'format-check')
    elif args.action == 'test':
        command([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v'], cwd=ROOT, timeout=120)
    elif args.action == 'doctor':
        doctor(args.target)
    elif args.action == 'targets':
        names = {p.stem for p in (ROOT / 'targets').glob('*.conf') if p.name != 'example.conf'}
        if (ROOT / '.env').exists():
            names.add(target(None)['TARGET_NAME'])
        print('\n'.join(sorted(names)) or 'No local targets; see docs/configuration.md')
    else:
        t = target(args.target)
        if args.action == 'dev' and args.provision:
            require(not args.config_only, 'Use plain dev for configuration-only synchronization')
            if args.dry_run:
                return provision_target(t, args)
            require(args.approve_upgrade, 'Package provisioning requires --approve-upgrade; --yes selects automatic confirmation')
            require(sys.stdin.isatty(), 'Run dev --provision from an interactive terminal')
            require(shutil.which('inotifywait'), 'Missing inotify-tools')
        if args.action in ('sync', 'plan', 'dev', 'display'):
            with shared_ssh(t) if args.interactive else nullcontext() as ssh_check:
                if args.action == 'dev':
                    if args.dry_run:
                        return sync(t, dry=True)
                    deployed = None
                    if args.provision:
                        if args.generate:
                            write_generated(only_stale=True)
                        if args.full_dev:
                            deployed = fingerprint()
                        provision_target(t, args, (lambda: sync(t)) if args.full_dev else None)
                    watch(t, args.debounce, args.generate, ssh_check, deployed)
                elif args.action == 'display':
                    output(remote(t, 'display'))
                else:
                    if args.generate:
                        write_generated(only_stale=True)
                    sync(t, args.action == 'plan' or args.dry_run)
        elif args.action == 'reload':
            components = [args.component] if args.component else list(registry())
            require(set(components) <= set(registry()), 'Unknown component')
            output(remote(t, 'reload', components=components))
        elif args.action == 'rollback':
            output(remote(t, 'rollback', backup=args.backup))
        elif args.action == 'screenshot':
            result = remote(t, 'screenshot')
            directory = ROOT / 'output'; directory.mkdir(exist_ok=True, mode=0o700)
            path = directory / ('desktop-' + time.strftime('%Y%m%dT%H%M%S') + '.png')
            data = base64.b64decode(result['png'], validate=True)
            with path.open('xb') as stream:
                path.chmod(0o600)
                stream.write(data)
            print(path)
        else:
            output(remote(t, args.action, **({'packages': packages(ROOT / 'packages/pacman/desktop.txt')} if args.action in ('status','logs') else {})))


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        main()
    except KeyboardInterrupt:
        log('INFO', 'Interrupted; remote transaction may require status inspection')
        sys.exit(130)
    except (ValueError, SyntaxError, RuntimeError, OSError, subprocess.SubprocessError, ConnectionError) as error:
        log('ERROR', str(error))
        sys.exit(2)
