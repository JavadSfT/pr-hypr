import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/lib'))
import common
spec = importlib.util.spec_from_file_location('agent', ROOT / 'scripts/deploy/target_agent.py')
agent = importlib.util.module_from_spec(spec); spec.loader.exec_module(agent)


class FoundationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'targets').mkdir()
        self.config = self.root / 'targets/vm.conf'
        self.base = 'TARGET_NAME=vm\nSSH_HOST=arch-vm\nPROFILE=vm\n'
        self.config.write_text(self.base)

    def test_literal_target_and_defaults(self):
        t = common.target('vm', self.root)
        self.assertEqual(t['SSH_PORT'], '22')
        self.assertEqual(t['SSH_HOST'], 'arch-vm')
        args = common.ssh_args(t)
        self.assertIn('StrictHostKeyChecking=yes', args)
        self.assertIn('BatchMode=yes', args)

    def test_target_rejects_shell_and_unknown_values(self):
        for extra in ['SSH_HOST=$(touch /tmp/oops)', 'PROFILE=other', 'STAGING_DIR=../escape', 'STAGING_DIR=backups', 'SSH_PORT=0', 'SSH_HOST=-oProxyCommand=evil', 'SSH_USER=root', 'UNKNOWN=x', 'SSH_PORT=22\nSSH_PORT=23', 'SSH_IDENTITY=relative-key', 'SSH_HOST="quoted"']:
            with self.subTest(extra=extra):
                self.config.write_text(self.base + extra + '\n')
                with self.assertRaises(ValueError):
                    common.target('vm', self.root)

    def test_target_name_traversal_and_multiple_targets(self):
        for name in ('../vm','',None,'a/b'):
            with self.assertRaises(ValueError):
                common.target(name, self.root)
        (self.root / 'targets/second.conf').write_text(self.base.replace('TARGET_NAME=vm', 'TARGET_NAME=second'))
        self.assertEqual(common.target('second', self.root)['TARGET_NAME'], 'second')

    def test_dependency_duplicates_and_unsafe_names(self):
        p = self.root / 'packages.txt'
        p.write_text('# comment\nkitty\nwaybar # note\n')
        self.assertEqual(common.packages(p), ['kitty','waybar'])
        for text in ('kitty\nkitty\n','--needed\n','foo;id\n'):
            p.write_text(text)
            with self.assertRaises(ValueError):
                common.packages(p)

    def test_profiles_and_ownership_manifest(self):
        manifest, files = common.build('vm')
        agent.validate_manifest(manifest)
        self.assertIn('hypr/hyprlock.conf', files)
        self.assertNotIn('hypr/local.lua', files)
        self.assertNotIn('hypr/hyprland.conf', files)
        self.assertTrue(all(not name.endswith('.in') for name in files))
        workstation, other = common.build('workstation')
        self.assertNotEqual(files['hypr/profile.lua'], other['hypr/profile.lua'])
        with self.assertRaises(ValueError):
            common.build('invalid')
        self.assertEqual({manifest['files'][n]['component'] for n in files if files[n] != other[n]}, {'hyprland', 'hyprpaper'})
        self.assertEqual(
            {name for name, spec in manifest['files'].items() if spec['component'] == 'vscode'},
            {'pr-hypr/vscode/launch.sh', 'pr-hypr/vscode/User/settings.json'},
        )

    def test_manifest_rejects_unmanaged_paths_and_mode(self):
        manifest, _ = common.build('vm')
        for name in ('../oops','hypr/local.lua','other/file','hypr/hyprland.conf'):
            broken = json.loads(json.dumps(manifest))
            broken['files'][name] = dict(component='hyprland', sha256='a'*64, mode=0o644)
            with self.assertRaises(ValueError):
                agent.validate_manifest(broken)
        manifest['files']['pr-hypr/vscode/User/keybindings.json'] = dict(
            component='vscode', sha256='a'*64, mode=0o644,
        )
        with self.assertRaisesRegex(ValueError, 'Unapproved VS Code path'):
            agent.validate_manifest(manifest)
        del manifest['files']['pr-hypr/vscode/User/keybindings.json']
        manifest['files']['hypr/profile.lua']['mode'] = 0o777
        with self.assertRaises(ValueError):
            agent.validate_manifest(manifest)

    def test_theme_is_deterministic_and_current(self):
        first = common.generated()
        self.assertEqual(first, common.generated())
        self.assertTrue(all(p.read_text() == value for p,value in first.items()))

    def test_log_no_color_noninteractive(self):
        stream = io.StringIO()
        with contextlib.redirect_stderr(stream), patch.dict(os.environ, {'NO_COLOR':'1'}):
            common.log('WARN','message')
        self.assertIn('[WARN] message', stream.getvalue())
        self.assertNotIn('\033', stream.getvalue())

    def test_no_session_skips_commands(self):
        with patch.object(agent, 'session', return_value=(None,'No active graphical session')), patch.object(agent, 'run') as command:
            messages = agent.reload_components(['hyprland','hyprlock','hypridle'])
        command.assert_not_called()
        self.assertIn('No active', messages[0])

    def test_reload_routing_does_not_lock_or_suspend(self):
        env = {'HYPRLAND_INSTANCE_SIGNATURE':'test', 'WAYLAND_DISPLAY':'wayland-1','DBUS_SESSION_BUS_ADDRESS':'unix:path=/run/user/1000/bus'}
        def result(args, **kw):
            return type('Result', (), {'stdout':'[]'})()
        with patch.object(agent, 'session', return_value=(env,'selected')), patch.object(agent,'run',side_effect=result) as run, patch.object(agent,'processes',return_value=[1234]), patch.object(agent,'stop_background'), patch.object(agent,'start_background',return_value='hyprpaper: restarted'), patch.object(agent.os,'kill') as kill, patch.object(agent.time,'sleep'):
            messages = agent.reload_components(['hyprland','waybar','kitty','mako','wofi','hypridle','hyprlock','hyprpaper','vscode'])
        self.assertEqual(kill.call_count, 2)
        self.assertIn(unittest.mock.call(1234, agent.signal.SIGUSR2), kill.call_args_list)
        self.assertEqual([x.args[0] for x in run.call_args_list], [['hyprctl','reload'],['hyprctl','-j','configerrors'],['makoctl','reload'],['makoctl','list']])
        self.assertTrue(any('manual restart' in m for m in messages))
        self.assertTrue(any('Super+Shift+V' in m for m in messages))

    def test_configerrors_is_failure_even_when_command_succeeds(self):
        with patch.object(agent, 'session',return_value=({},'selected')), patch.object(agent,'run',return_value=type('R',(),{'stdout':'["bad option"]'})()), patch.object(agent.time,'sleep'):
            with self.assertRaises(agent.ConfigFailure):
                agent.reload_components(['hyprland'])

    def test_ambiguous_instances_and_explicit_selection(self):
        instances = [{'instance':'one','wl_socket':'wayland-1'},{'instance':'two','wl_socket':'wayland-2'}]
        with patch.object(agent.shutil,'which',return_value='/usr/bin/hyprctl'), patch.object(agent.Path,'is_dir',return_value=True), patch.object(agent.Path,'exists',return_value=True), patch.object(agent.Path,'stat',return_value=type('S',(),{'st_uid':os.getuid()})()), patch.object(agent,'run',return_value=type('R',(),{'stdout':json.dumps(instances)})()):
            env, msg = agent.session()
            self.assertIsNone(env); self.assertIn('Multiple', msg)
            env, msg = agent.session('two')
            self.assertEqual(env['HYPRLAND_INSTANCE_SIGNATURE'],'two')
            with self.assertRaises(ValueError):
                agent.session('missing')

    def test_target_version_and_legacy_format_detection(self):
        worker=agent.Worker(self.root)
        with patch.object(agent.shutil,'which',return_value='Hyprland'), patch.object(agent,'run',return_value=type('R',(),{'stdout':'Hyprland 0.57.2'})()):
            self.assertIn('0.57.2',worker.compatible())
            path=self.root/'.config/hypr/hyprland.conf';path.parent.mkdir(parents=True);path.write_text('old')
            with self.assertRaises(ValueError):worker.compatible()
            path.unlink()
        for version in ('0.54.3','0.58.0','unrecognized'):
            with patch.object(agent.shutil,'which',return_value='Hyprland'), patch.object(agent,'run',return_value=type('R',(),{'stdout':version})()):
                with self.assertRaises(ValueError):worker.compatible()

    def test_native_validation_uses_staged_modules_and_private_runtime(self):
        worker=agent.Worker(self.root)
        manifest,files=common.build('vm')
        stage=self.root/'staging';stage.mkdir()
        for name,data in files.items():
            path=stage/'files'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
        def native(args,**kw):
            if '--help' in args:return type('R',(),{'stdout':'--verify-config','stderr':'','returncode':0})()
            if '--verify-config' in args:
                self.assertIn(str(stage/'files/hypr'),(stage/'verify.lua').read_text())
                self.assertEqual(kw['env']['XDG_RUNTIME_DIR'],str(stage/'verify-runtime'))
                self.assertNotIn('HYPRLAND_INSTANCE_SIGNATURE',kw['env'])
            return type('R',(),{'stdout':'','stderr':'','returncode':0})()
        with patch.object(agent.shutil,'which',return_value='/usr/bin/luac'),patch.object(agent,'run',side_effect=native):
            messages=worker.staged_validation(stage,manifest)
        self.assertIn('verify-config passed',messages[0])
        def reject(args,**kw):
            return type('R',(),{'stdout':'--verify-config' if '--help' in args else 'config parsing error','stderr':'','returncode':0})()
        with patch.object(agent.shutil,'which',return_value='/usr/bin/luac'),patch.object(agent,'run',side_effect=reject):
            with self.assertRaises(agent.ConfigFailure):worker.staged_validation(stage,manifest)

    def test_upstream_empty_instances_response_is_no_session(self):
        with patch.object(agent.shutil,'which',return_value='/usr/bin/hyprctl'),patch.object(agent.Path,'is_dir',return_value=True),patch.object(agent.Path,'stat',return_value=type('S',(),{'st_uid':os.getuid()})()),patch.object(agent,'run',return_value=type('R',(),{'stdout':'\n]'})()):
            env,message=agent.session('stale_selection')
            self.assertIsNone(env)
            self.assertIn('No active',message)

    def test_mako_not_reloaded_across_sessions(self):
        env={'HYPRLAND_INSTANCE_SIGNATURE':'one','WAYLAND_DISPLAY':'wayland-1','DBUS_SESSION_BUS_ADDRESS':'unix:path=/run/user/1000/bus'}
        with patch.object(agent,'session',return_value=(env,'selected')),patch.object(agent,'processes',return_value=[]),patch.object(agent,'user_processes',return_value=[9999]),patch.object(agent,'run') as command:
            messages=agent.reload_components(['mako'])
        command.assert_not_called()
        self.assertIn('reload skipped',messages[-1])

    def test_structural_validation_rejects_broken_component_files(self):
        for name,data in [('waybar/style.css',b'* { color: red;'),('hypr/hyprlock.conf',b'background {\n'),('wofi/config',b'missing equals'),('waybar/config.json',b'{broken}'),('waybar/config',b'{broken}'),('kitty/kitty.conf',b'contains\0nul')]:
            with self.subTest(name=name):
                with self.assertRaises(ValueError):agent.structural(name,data)
        agent.structural('waybar/style.css',b'/* { ignored */ * { font-family: "{quoted}"; }')
        with self.assertRaises(ValueError):agent.structural('waybar/config.jsonc',b'{/*comment*/}')

    def test_empty_configerror_lines_are_not_configuration_failures(self):
        with patch.object(agent, 'session',return_value=({},'selected')), patch.object(agent,'run',return_value=type('R',(),{'stdout':'["", "  "]'})()), patch.object(agent.time,'sleep'):
            messages=agent.reload_components(['hyprland'])
        self.assertIn('configerrors empty',messages[-1])

    def test_dotenv_selects_default_target_and_is_literal(self):
        (self.root/'.env').write_text('TARGET_NAME=local-vm\nSSH_HOST=example.invalid\nSSH_USER=developer\nSSH_PORT=2222\n')
        result=common.target(None,self.root)
        self.assertEqual(result['TARGET_NAME'],'local-vm')
        self.assertEqual(result['SSH_HOST'],'example.invalid')
        self.assertEqual(result['SSH_PORT'],'2222')
        self.assertEqual(common.target('local-vm',self.root),result)
        self.assertEqual(common.target('vm',self.root)['SSH_HOST'],'arch-vm')
        with self.assertRaises(ValueError):common.target('unknown',self.root)
        (self.root/'.env').write_text('TARGET_NAME=local-vm\nSSH_HOST=$(touch marker)\n')
        with self.assertRaises(ValueError):common.target(None,self.root)
