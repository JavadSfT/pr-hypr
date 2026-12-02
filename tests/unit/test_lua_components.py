"""Lua sources generate native component configs; source-only files never deploy."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/lib'))
import common


class LuaComponentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ('config', 'themes', 'profiles', 'scripts/lib'):
            shutil.copytree(ROOT / name, self.root / name)

    def test_editing_lua_source_rejects_stale_native_config(self):
        source = self.root / 'config/hyprpaper/hyprpaper.lua'
        source.write_text('return function(theme) return "ipc = 0\\n" end\n')
        with self.assertRaisesRegex(ValueError, 'make theme'):
            common.generated(self.root)

    def test_lua_generator_sources_are_excluded_from_deployment(self):
        source = self.root / 'config/hyprpaper/hyprpaper.lua'
        source.write_text('return function(theme) return "ipc = 0\\n" end\n')
        manifest, files = common.build('vm', self.root)
        self.assertIn('hyprpaper/hyprpaper.conf', files)
        self.assertNotIn('hyprpaper/hyprpaper.lua', files)

    def test_native_output_edits_reject_cached_generation(self):
        output = self.root / 'config/hyprlock/hyprlock.conf'
        output.write_text(output.read_text().replace('rgba(181818ff)', 'rgba(000000ff)'))
        with self.assertRaisesRegex(ValueError, 'make theme'):
            common.generated(self.root)

    def test_generated_checks_do_not_execute_lua(self):
        from unittest.mock import patch
        with patch.object(common.subprocess, 'run', side_effect=AssertionError('check must remain read-only')):
            result = common.generated(self.root)
        self.assertIn(self.root / 'config/hyprlock/hyprlock.conf', result)

    def test_real_lua_generation_uses_theme_and_new_source(self):
        import os
        interpreter = next((shutil.which(name) for name in (os.environ.get('LUA', ''), 'lua5.4', 'lua5.3', 'lua') if name and shutil.which(name)), None)
        if not interpreter:
            self.skipTest('Lua interpreter unavailable; install lua5.4 or set LUA')
        source = self.root / 'config/hyprpaper/hyprpaper.lua'
        source.write_text('return function(theme) return "ipc = 0\\n" end\n')
        tokens = self.root / 'themes/default/theme.conf'
        theme = json.loads(tokens.read_text())
        theme['background'] = '#112233'
        tokens.write_text(json.dumps(theme))
        result = common.generated(self.root, render_lua=True)
        self.assertEqual(result[source.with_suffix('.conf')].split('\n', 2)[2], 'ipc = 0\n')
        self.assertIn('color = rgba(112233ff)', result[self.root / 'config/hyprlock/hyprlock.conf'])
        for path, text in result.items():
            path.write_text(text)
        self.assertEqual(common.generated(self.root), result)
        source.write_text('return function(theme) return os.execute("false") end\n')
        with self.assertRaisesRegex(ValueError, 'Lua generation failed'):
            common.generated(self.root, render_lua=True)
