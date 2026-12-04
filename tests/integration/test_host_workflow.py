"""Exercise CLI through fake SSH/rsync/component binaries in a temporary repo/home."""
import importlib.util
import json
import os
from pathlib import Path
import pty
import shutil
import shlex
import signal
import subprocess
import sys
import tempfile
import termios
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


class HostWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='hypr-host-test-')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.repo = self.base/'repo'
        self.home = self.base/'target-home'; self.home.mkdir()
        shutil.copytree(ROOT,self.repo,ignore=shutil.ignore_patterns('.git','.codex','.aws','__pycache__','output','.local','.env','.env.*'))
        self.bin = self.base/'bin'; self.bin.mkdir()
        self.trace = self.base/'commands.jsonl'
        self.tool('ssh', '''import json,os,subprocess,sys
with open(os.environ['COMMAND_TRACE'],'a') as f: f.write(json.dumps(['ssh',*sys.argv[1:-1]])+'\\n')
if '-N' in sys.argv or '-O' in sys.argv: sys.exit(0)
if '-t' in sys.argv:
 if os.environ.get('FAIL_PROVISION'): sys.exit(2)
 import shlex,tempfile,time
 from pathlib import Path
 recipe=json.loads(shlex.split(sys.argv[-1])[-1])
 token=recipe.get('startup_token')
 if token:
  import termios,tty
  original_terminal=termios.tcgetattr(sys.stdin.fileno())
  tty.setraw(sys.stdin.fileno())
  with tempfile.TemporaryDirectory(prefix='pr-hypr-startup-',dir='/tmp') as name:
   print('PR_HYPR_READY:'+token+':'+name,flush=True)
   deadline=time.monotonic()+10
   while not (Path(name)/'continue').exists():
    if time.monotonic()>deadline: sys.exit(4)
    time.sleep(0.02)
   if (Path(name)/'continue').read_text()!=token: sys.exit(5)
   if not (Path.home()/'.config/hypr/hyprland.lua').is_file(): sys.exit(3)
   if os.environ.get('ACTIVATION_MARKER'): Path(os.environ['ACTIVATION_MARKER']).touch()
   with open(os.environ['COMMAND_TRACE'],'a') as f: f.write(json.dumps(['activate-on-original-tty'])+'\\n')
  termios.tcsetattr(sys.stdin.fileno(),termios.TCSANOW,original_terminal)
 sys.exit(0)
if os.environ.get('FAIL_SSH') or (os.environ.get('FAIL_SSH_FILE') and os.path.exists(os.environ['FAIL_SSH_FILE'])): sys.exit(255)
data=sys.stdin.read()
if data and json.loads(data).get('action')=='apply' and os.environ.get('SLOW_APPLY_MARKER'):
 import pathlib,time
 pathlib.Path(os.environ['SLOW_APPLY_MARKER']).touch(); time.sleep(0.5)
r=subprocess.run(['/bin/sh','-c',sys.argv[-1]],input=data,text=True,capture_output=True)
sys.stdout.write(r.stdout); sys.stderr.write(r.stderr); sys.exit(r.returncode)
''')
        self.tool('rsync', '''import json,os,pathlib,shutil,sys
with open(os.environ['COMMAND_TRACE'],'a') as f: f.write(json.dumps(['rsync',*sys.argv[1:]])+'\\n')
if os.environ.get('FAIL_RSYNC'): sys.exit(23)
source=sys.argv[-2]; dest=sys.argv[-1].split(':',1)[1]
shutil.copytree(source,dest,dirs_exist_ok=True)
''')
        self.tool('Hyprland', '''import sys
if '--version' in sys.argv: print('Hyprland 0.57.2')
elif '--help' in sys.argv: print('--verify-config --config')
elif '--verify-config' in sys.argv: print('Configuration verified')
else: sys.exit(1)
''')
        self.tool('luac','import sys\nsys.exit(0)\n')
        self.tool('hyprctl',"print('[]')\n")
        self.env = dict(os.environ, HOME=str(self.home), XDG_STATE_HOME=str(self.home/'.local/state'), PATH=str(self.bin)+':'+os.environ['PATH'], COMMAND_TRACE=str(self.trace), PYTHONDONTWRITEBYTECODE='1')
        self.env.pop('HYPR_TARGET',None)
        self.env.pop('TARGET',None)
        (self.repo/'targets/mock.conf').write_text('TARGET_NAME=mock\nSSH_HOST=mock\nPROFILE=vm\n')
        self.state = self.home/'.local/state/hypr-framework'

    def tool(self, name, source):
        p=self.bin/name;p.write_text('#!'+sys.executable+'\n'+source);p.chmod(0o755)

    def cli(self, *args, extra_env=None):
        return subprocess.run([sys.executable,'-B',str(self.repo/'scripts/framework.py'),*args],cwd=self.repo,env=dict(self.env,**(extra_env or {})),text=True,capture_output=True,timeout=20)

    def test_plan_sync_reload_backup_rollback(self):
        result=self.cli('plan','--target','mock')
        self.assertEqual(result.returncode,0,result.stderr+result.stdout)
        self.assertFalse(self.state.exists())
        result=self.cli('sync','--target','mock')
        self.assertEqual(result.returncode,0,result.stderr+result.stdout)
        self.assertTrue((self.home/'.config/hypr/hyprland.lua').is_file())
        self.assertIn('runtime',result.stdout)
        first=json.loads((self.state/'current.json').read_text())['id']
        (self.repo/'config/waybar/style.css').write_text('/* change */\n'+(self.repo/'config/waybar/style.css').read_text())
        # Rendered files cannot be edited out of sync with their source template.
        result=self.cli('sync','--target','mock')
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(json.loads((self.state/'current.json').read_text())['id'],first)
        result=self.cli('reload','--target','mock','--component','waybar')
        self.assertEqual(result.returncode,0,result.stderr+result.stdout)
        result=self.cli('backups','--target','mock')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn(first,result.stdout)
        result=self.cli('rollback','--target','mock')
        self.assertEqual(result.returncode,0,result.stderr+result.stdout)
        self.assertFalse((self.home/'.config/hypr/hyprland.lua').exists())
        calls=[json.loads(line) for line in self.trace.read_text().splitlines()]
        rsync=[line for line in calls if line[0]=='rsync']
        self.assertEqual(len(rsync),1)
        self.assertIn('--protect-args',rsync[0]);self.assertNotIn('--delete',rsync[0])

    def test_only_void_is_available_and_unsafe_native_text_blocks_build(self):
        result = self.cli('theme', 'list')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['themes'], ['void'])
        result = self.cli('theme', 'info', 'obsidian')
        self.assertNotEqual(result.returncode, 0)
        override = self.repo / 'themes/default/messages.json'
        override.write_text(json.dumps({'categories': {'lock': ['cmd[update:1000] echo invalid']}}))
        result = self.cli('theme', 'build')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Unsafe native text', result.stderr)

    def test_custom_login_greeting_renders_with_quotes_and_unicode(self):
        greeting = 'It\'s "alive" — Ω; $(touch INJECTED) `echo nope` $HOME \\ beyond'
        override = self.repo / 'themes/default/messages.json'
        override.write_text(json.dumps({'categories': {'login': [greeting]}}))
        result = self.cli('theme', 'build')
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        script = (self.repo / 'config/system-ui/greeter.sh').read_text()
        arguments = shlex.split(next(line for line in script.splitlines() if line.startswith('exec ')))
        self.assertEqual(arguments[arguments.index('--greeting') + 1], greeting)
        result = self.cli('check')
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertFalse((self.repo / 'INJECTED').exists())

    def test_dev_provision_dry_run_uses_the_target_profile_and_aur_manifests(self):
        result = self.cli('dev', '--target', 'mock', '--provision', '--approve-upgrade',
                          '--with-apps', '--with-development', '--with-aur',
                          '--aur-helper', 'paru', '--with-system-ui', '--dry-run')
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertEqual(plan['profile'], 'vm')
        self.assertIn('swaybg', plan['pacman'])
        self.assertIn('plymouth', plan['pacman'])
        self.assertIn('greetd-tuigreet', plan['pacman'])
        self.assertEqual(plan['local_package'], 'pr-hypr-void-system-ui')
        self.assertEqual(set(plan['aur']), {'google-chrome', 'spotify', 'visual-studio-code-bin'})
        self.assertFalse(self.trace.exists())
        self.assertFalse(self.state.exists())

    def test_make_dev_dry_run_selects_full_provisioning_without_ssh(self):
        result = subprocess.run(
            ['make', '--no-print-directory', 'dev', 'TARGET=mock', 'DEV_FLAGS=--dry-run'], cwd=self.repo, env=self.env,
            capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertTrue(plan['activate_system_ui'])
        self.assertEqual(set(plan['aur']), {'google-chrome', 'spotify', 'visual-studio-code-bin'})
        self.assertFalse(self.trace.exists())

    def test_make_dev_activates_system_ui_after_successful_user_sync(self):
        if not shutil.which('inotifywait'):
            self.skipTest('inotify-tools is unavailable')
        marker = self.base / 'activation'
        master, slave = pty.openpty()
        try:
            process = subprocess.Popen(
                ['bash', str(self.repo / 'dev.sh'), '--target', 'mock'], cwd=self.repo,
                env=dict(self.env, ACTIVATION_MARKER=str(marker)), stdin=slave,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            try:
                deadline = time.monotonic() + 10
                while not marker.exists() and process.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.05)
                self.assertTrue(marker.exists(), 'system UI activation did not follow configuration sync')
                self.assertTrue((self.state / 'current.json').exists())
            finally:
                if process.poll() is None:
                    process.send_signal(signal.SIGTERM)
                process.wait(timeout=10)
        finally:
            os.close(slave)
            os.close(master)
        calls = [json.loads(line) for line in self.trace.read_text().splitlines()]
        privileged = [index for index, call in enumerate(calls) if '-t' in call]
        transfer = next(index for index, call in enumerate(calls) if call[0] == 'rsync')
        activation = next(index for index, call in enumerate(calls) if call[0] == 'activate-on-original-tty')
        self.assertEqual(len(privileged), 1)
        self.assertLess(privileged[0], transfer)
        self.assertLess(transfer, activation)

    def test_remote_provision_failure_stops_before_managed_sync(self):
        master, slave = pty.openpty()
        try:
            result = subprocess.run(
                [sys.executable, '-B', str(self.repo / 'scripts/framework.py'), 'dev',
                 '--target', 'mock', '--interactive', '--provision', '--approve-upgrade'],
                cwd=self.repo, env=dict(self.env, FAIL_PROVISION='1'),
                stdin=slave, capture_output=True, text=True, timeout=15,
            )
        finally:
            os.close(slave)
            os.close(master)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Target package provisioning failed', result.stderr)
        calls = [json.loads(line) for line in self.trace.read_text().splitlines()]
        self.assertTrue(any('-t' in call for call in calls))
        self.assertFalse(any(call[0] == 'rsync' for call in calls))
        self.assertFalse(self.state.exists())

    def test_full_startup_sync_failure_never_activates_system_ui(self):
        marker = self.base / 'activation'
        master, slave = pty.openpty()
        original_terminal = termios.tcgetattr(slave)
        try:
            result = subprocess.run(
                ['bash', str(self.repo / 'dev.sh'), '--target', 'mock'], cwd=self.repo,
                env=dict(self.env, FAIL_RSYNC='1', ACTIVATION_MARKER=str(marker)),
                stdin=slave, capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(termios.tcgetattr(slave), original_terminal)
        finally:
            os.close(slave)
            os.close(master)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(marker.exists())
        self.assertFalse((self.state / 'current.json').exists())
        calls = [json.loads(line) for line in self.trace.read_text().splitlines()]
        self.assertEqual(sum('-t' in call for call in calls), 1)
        self.assertFalse(any(call[0] == 'activate-on-original-tty' for call in calls))

    def test_failed_transfer_preserves_live_files(self):
        result=self.cli('sync','--target','mock',extra_env={'FAIL_RSYNC':'1'})
        self.assertNotEqual(result.returncode,0)
        self.assertFalse((self.home/'.config').exists())
        self.assertFalse((self.state/'current.json').exists())

    def test_disconnected_ssh_does_not_report_success(self):
        result=self.cli('sync','--target','mock',extra_env={'FAIL_SSH':'1'})
        self.assertNotEqual(result.returncode,0)
        self.assertIn('live apply was not started',result.stderr)
        self.assertNotIn('[SUCCESS] Managed deployment',result.stderr)
        self.assertFalse(self.state.exists())

    def test_interactive_deploy_applies_local_vm_display_mode(self):
        target = self.repo / 'targets/mock.conf'
        with target.open('a') as stream:
            stream.write('VM_DISPLAY_MODE=1920x1080@60\n')
        result = self.cli('sync', '--target', 'mock', '--interactive', '--generate')
        self.assertEqual(result.returncode, 0, result.stderr)
        profile = self.home / '.config/hypr/profile.lua'
        self.assertIn('mode = "1920x1080@60"', profile.read_text())
        self.assertNotIn('1920x1080', (self.repo / 'profiles/vm/profile.lua').read_text())
        calls = [json.loads(line) for line in self.trace.read_text().splitlines()]
        self.assertTrue(any('-N' in call and 'BatchMode=no' in call for call in calls))
        self.assertTrue(any('-O' in call and 'exit' in call for call in calls))

    def test_installer_dry_run_no_side_effects_and_both_profiles(self):
        before=set(self.home.rglob('*'))
        for profile in ('vm','workstation'):
            result=self.cli('install','--profile',profile,'--dry-run','--with-apps','--with-aur','--aur-helper','paru')
            self.assertEqual(result.returncode,0,result.stderr)
            plan=json.loads(result.stdout)
            self.assertIn('telegram-desktop',plan['pacman'])
            self.assertIn('spotify',plan['aur'])
        self.assertEqual(before,set(self.home.rglob('*')))
        self.assertFalse(self.trace.exists())

    def test_make_defaults_and_missing_target(self):
        for goal in ('check','install-plan','help','targets'):
            result=subprocess.run(['make',goal],cwd=self.repo,env=self.env,text=True,capture_output=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        result=self.cli('sync')
        self.assertNotEqual(result.returncode,0)
        self.assertFalse(self.trace.exists())

    def test_watcher_catches_new_files_and_cleans_monitor_on_sigterm(self):
        if not shutil.which('inotifywait'):
            self.skipTest('inotifywait unavailable')
        process=subprocess.Popen([sys.executable,'-B',str(self.repo/'scripts/framework.py'),'dev','--target','mock','--debounce','0.05'],cwd=self.repo,env=self.env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        def cleanup():
            if process.poll() is None:
                process.send_signal(signal.SIGTERM)
                try: process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill(); process.wait()
        self.addCleanup(cleanup)
        def wait_until(predicate):
            deadline=time.monotonic()+10
            while time.monotonic()<deadline:
                self.assertIsNone(process.poll(),'Watcher exited unexpectedly')
                if predicate(): return
                time.sleep(0.05)
            self.fail('Watcher did not reconcile source change')
        wait_until(lambda: (self.state/'current.json').is_file())
        initial=json.loads((self.state/'current.json').read_text())['id']
        extra=self.repo/'config/waybar/nested/new.css';extra.parent.mkdir();extra.write_text('/* created */\n')
        wait_until(lambda: (self.home/'.config/waybar/nested/new.css').is_file())
        extra.rename(extra.with_name('renamed.css'))
        wait_until(lambda: (self.home/'.config/waybar/nested/renamed.css').is_file() and not (self.home/'.config/waybar/nested/new.css').exists())
        extra.with_name('renamed.css').unlink()
        wait_until(lambda: not (self.home/'.config/waybar/nested/renamed.css').exists())
        time.sleep(0.1)
        children=Path(f'/proc/{process.pid}/task/{process.pid}/children').read_text().split()
        monitor=[]
        for pid in children:
            p=Path('/proc')/pid/'comm'
            if p.exists() and p.read_text().strip()=='inotifywait':monitor.append(int(pid))
        process.send_signal(signal.SIGTERM);process.wait(timeout=5)
        self.assertEqual(process.returncode,130)
        self.assertTrue(monitor,'No monitor child found')
        for pid in monitor:
            with self.assertRaises(ProcessLookupError):os.kill(pid,0)

    def test_watcher_retries_transport_and_reconciles_changes_during_apply(self):
        if not shutil.which('inotifywait'):
            self.skipTest('inotifywait unavailable')
        blocked=self.base/'ssh-unavailable';blocked.touch()
        marker=self.base/'applying'
        env=dict(self.env,FAIL_SSH_FILE=str(blocked),SLOW_APPLY_MARKER=str(marker))
        process=subprocess.Popen([sys.executable,'-B',str(self.repo/'scripts/framework.py'),'dev','--target','mock','--debounce','0.05'],cwd=self.repo,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        def cleanup():
            if process.poll() is None:
                process.terminate()
                try:process.wait(timeout=5)
                except subprocess.TimeoutExpired:process.kill();process.wait()
        self.addCleanup(cleanup)
        def wait_until(predicate):
            deadline=time.monotonic()+12
            while time.monotonic()<deadline:
                self.assertIsNone(process.poll())
                if predicate():return
                time.sleep(0.05)
            self.fail('Watcher retry/reconciliation timed out')
        wait_until(lambda:self.trace.exists())
        blocked.unlink()
        wait_until(marker.exists)
        (self.repo/'config/waybar/during-apply.css').write_text('/* queued during transfer/apply */\n')
        wait_until(lambda:(self.home/'.config/waybar/during-apply.css').exists())
        time.sleep(0.2)
        process.send_signal(signal.SIGINT);process.wait(timeout=5)
        self.assertEqual(process.returncode,130)
        ssh_calls=[json.loads(line) for line in self.trace.read_text().splitlines() if json.loads(line)[0]=='ssh']
        self.assertGreaterEqual(len(ssh_calls),7)

    def test_dev_entrypoint_starts_watcher_from_another_directory(self):
        (self.repo/'.env').write_text('TARGET_NAME=dotenv-vm\nSSH_HOST=mock\nPROFILE=vm\n')
        process=subprocess.Popen(['bash',str(self.repo/'dev.sh'),'--config-only','--debounce','0.05'],cwd=self.base,env=self.env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        def cleanup():
            if process.poll() is None:
                process.terminate()
                try:process.wait(timeout=5)
                except subprocess.TimeoutExpired:process.kill();process.wait()
        self.addCleanup(cleanup)
        deadline=time.monotonic()+10
        while time.monotonic()<deadline and not (self.state/'current.json').exists():
            if process.poll() is not None:break
            time.sleep(0.05)
        self.assertTrue((self.state/'current.json').exists(),'dev.sh did not perform initial synchronization')
        extra=self.repo/'config/waybar/from-wrapper.css';extra.write_text('/* watched */\n')
        deadline=time.monotonic()+10
        while time.monotonic()<deadline and not (self.home/'.config/waybar/from-wrapper.css').exists():time.sleep(0.05)
        self.assertTrue((self.home/'.config/waybar/from-wrapper.css').exists())
        process.terminate();process.wait(timeout=5)
        self.assertEqual(process.returncode,130)
        calls=[json.loads(line) for line in self.trace.read_text().splitlines()]
        start=next(call for call in calls if call[0]=='ssh' and '-N' in call)
        socket=start[start.index('-S')+1]
        self.assertIn('BatchMode=no',start)
        remote=[call for call in calls if call[0]=='ssh' and '-N' not in call and '-O' not in call]
        self.assertTrue(remote)
        self.assertTrue(all(call[call.index('-S')+1]==socket and 'BatchMode=yes' in call for call in remote))
        transfers=[call for call in calls if call[0]=='rsync']
        self.assertTrue(transfers)
        self.assertTrue(all(socket in call[call.index('-e')+1] for call in transfers))
        self.assertTrue(any(call[0]=='ssh' and '-O' in call and 'exit' in call for call in calls))
        self.assertFalse(Path(socket).parent.exists(),'Temporary SSH state was not cleaned')

    def test_dev_entrypoint_regenerates_changed_lua_before_sync(self):
        interpreter=next((shutil.which(name) for name in (os.environ.get('LUA',''),'lua5.4','lua5.3','lua') if name and shutil.which(name)),None)
        if not interpreter:self.skipTest('Lua interpreter unavailable')
        process=subprocess.Popen(['bash',str(self.repo/'dev.sh'),'--config-only','--target','mock','--debounce','0.05'],cwd=self.base,env=self.env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        def cleanup():
            if process.poll() is None:
                process.terminate()
                try:process.wait(timeout=5)
                except subprocess.TimeoutExpired:process.kill();process.wait()
        self.addCleanup(cleanup)
        deadline=time.monotonic()+10
        while time.monotonic()<deadline and not (self.state/'current.json').exists():
            if process.poll() is not None:break
            time.sleep(0.05)
        self.assertTrue((self.state/'current.json').exists())
        source=self.repo/'config/hyprpaper/hyprpaper.lua'
        source.write_text('return function(theme) return "ipc = 0\\n" end\n')
        output=self.home/'.config/hyprpaper/hyprpaper.conf'
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            if output.exists() and output.read_text().split('\n',2)[-1]=='ipc = 0\n':break
            time.sleep(0.05)
        self.assertEqual(output.read_text().split('\n',2)[-1],'ipc = 0\n')
        self.assertFalse((self.home/'.config/hyprpaper/hyprpaper.lua').exists())
        process.terminate();process.wait(timeout=5)
