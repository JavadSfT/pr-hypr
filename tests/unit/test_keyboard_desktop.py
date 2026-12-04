import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[2]
LUA = shutil.which("lua")


class FileManagerTests(unittest.TestCase):
    def test_launches_with_paths_intact_when_preferences_cannot_be_applied(self):
        for preference_status in (0, 1):
            with self.subTest(preference_status=preference_status), TemporaryDirectory(prefix='void files ') as home:
                root = Path(home)
                for name, body in {
                    'xfconf-query': f'#!/bin/sh\nexit {preference_status}\n',
                    'thunar': '#!/bin/sh\nprintf "%s\\n" "$@"\n',
                }.items():
                    command = root / name
                    command.write_text(body)
                    command.chmod(0o755)
                result = subprocess.run(
                    ['/bin/bash', str(ROOT / 'config/thunar/launch.sh'), '/tmp/my files'],
                    env={'HOME': home, 'PATH': home}, capture_output=True, text=True, timeout=5,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(), ['/tmp/my files'])
                self.assertEqual('Could not apply' in result.stderr, preference_status != 0)


class ShortcutMenuTests(unittest.TestCase):
    def test_displays_keyboard_descriptions_from_the_active_session(self):
        with TemporaryDirectory() as home:
            path = Path(home)
            commands = {
                "hyprctl": """#!/bin/sh
printf '%s\n' '[
  {"description":"Resize window","modmask":68,"key":"right","keycode":0},
  {"description":"Raw key","modmask":64,"key":"","keycode":20},
  {"description":"Pointer action","modmask":64,"key":"mouse:272","mouse":true}
]'
""",
                "wofi": '#!/bin/sh\ncat > "$HOME/rows"\nprintf "%s\\n" "Ignored selection"\n',
            }
            for name, body in commands.items():
                command = path / name
                command.write_text(body)
                command.chmod(0o755)
            menu = ROOT / "config/hypr/scripts/shortcuts.py"
            env = dict(os.environ, HOME=home, PATH=f"{home}:{os.defpath}")
            result = subprocess.run([sys.executable, str(menu)], env=env, capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, b"")
            self.assertEqual(
                (path / "rows").read_text().splitlines(),
                ["Super + Ctrl + Right    Resize window", "Super + Code 20    Raw key"],
            )


class VscodeLauncherTests(unittest.TestCase):
    def test_selects_an_installed_editor_and_keeps_paths_with_spaces_intact(self):
        launcher = ROOT / "config/vscode/launch.sh"
        with TemporaryDirectory(prefix="void editor ") as home:
            data_dir = Path(home) / ".config/pr-hypr/vscode"
            for name in ("code-oss", "codium"):
                executable = Path(home) / name
                executable.write_text('#!/bin/sh\nprintf "%s\\n" "${0##*/}" "$@"\n')
                executable.chmod(0o755)
            result = subprocess.run(
                ["/bin/bash", str(launcher), "/tmp/my project"],
                env={"HOME": home, "PATH": home},
                capture_output=True, text=True, timeout=5, check=True,
            )
            self.assertEqual(result.stdout.splitlines(), [
                "code-oss", "--user-data-dir", str(data_dir),
                "--extensions-dir", str(data_dir / "extensions"), "/tmp/my project",
            ])

    def test_missing_editor_notifies_the_session(self):
        launcher = ROOT / "config/vscode/launch.sh"
        with TemporaryDirectory() as home:
            hyprctl = Path(home) / "hyprctl"
            hyprctl.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$HOME/notify"\n')
            hyprctl.chmod(0o755)
            result = subprocess.run(
                ["/bin/bash", str(launcher)], env={"HOME": home, "PATH": home},
                capture_output=True, text=True, timeout=5,
            )
            self.assertEqual(result.returncode, 127)
            self.assertIn("VS Code is unavailable", result.stderr)
            self.assertEqual((Path(home) / "notify").read_text().splitlines()[-1], result.stderr.strip())


@unittest.skipUnless(LUA, "Lua interpreter unavailable")
class KeyboardDesktopTests(unittest.TestCase):
    def test_vm_override_keeps_workspace_feedback_and_disables_geometry_motion(self):
        subprocess.run([LUA, "-"], cwd=ROOT, text=True, check=True, input="""
local animations, decoration = {}, nil
hl = {
    curve = function() end,
    config = function(values) decoration = values.decoration end,
    animation = function(values) animations[values.leaf] = values end,
}
local motion = dofile("config/hypr/modules/animations.lua")
motion("balanced")
assert(animations.windowsMove.enabled)
assert(animations.windowsIn.spring)
assert(animations.fadeIn.speed < animations.windowsIn.speed)
assert(animations.workspaces.style:match("^slidefade "))
assert(animations.specialWorkspace.style:match("^slidefadevert "))
motion("vm")
assert(not animations.windowsMove.enabled)
assert(animations.windowsIn.enabled)
assert(animations.windowsIn.speed <= 2.5)
assert(not animations.layersIn.enabled)
assert(animations.workspaces.style == "fade")
assert(animations.specialWorkspace.style == "fade")
assert(not decoration.blur.enabled and not decoration.shadow.enabled)
""")

    def test_workspace_and_window_controls_use_keyboard(self):
        subprocess.run([LUA, "-"], cwd=ROOT, text=True, check=True, input="""
local bindings = {}
local function args(value) return value end
hl = {
    bind = function(key, action, options)
        assert(not key:lower():find("mouse"), key)
        assert(not bindings[key], key)
        bindings[key] = { action = action, options = options }
    end,
    config = function(config)
        assert(config.input.follow_mouse == 0)
        assert(config.input.float_switch_override_focus == 0)
        assert(config.cursor.hide_on_key_press)
    end,
    workspace_rule = function() end,
    dsp = {
        exec_cmd = args, focus = args, layout = args,
        window = setmetatable({}, { __index = function() return args end }),
        workspace = { toggle_special = args },
    },
}
local directory = "config/hypr/modules/"
dofile(directory .. "input.lua")
dofile(directory .. "keybindings.lua")
dofile(directory .. "workspaces.lua")
local resize = bindings["SUPER + CTRL + right"]
assert(resize.action.x > 0 and resize.action.relative and resize.options.repeating)
assert(bindings["SUPER + Page_Down"].action.workspace == "m+1")
assert(bindings["SUPER + CTRL + 0"].action.follow == false)
assert(bindings["SUPER + F1"].options.description)
assert(bindings["SUPER + V"].action == "kitty vim")
assert(bindings["SUPER + SHIFT + V"].action:find("pr%-hypr/vscode/launch.sh"))
assert(bindings["SUPER + SHIFT + V"].options.description)
""")
