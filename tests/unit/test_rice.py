import base64
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts/lib'))
import common
spec=importlib.util.spec_from_file_location('rice_agent',ROOT/'scripts/deploy/target_agent.py')
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)


class RiceTests(unittest.TestCase):
    def test_wallpaper_is_owned_binary_and_structurally_validated(self):
        manifest,files=common.build('vm')
        self.assertIn('hyprpaper/obsidian.png',files)
        self.assertTrue(files['hyprpaper/obsidian.png'].startswith(b'\x89PNG\r\n\x1a\n'))
        a.structural('hyprpaper/obsidian.png',files['hyprpaper/obsidian.png'])
        with self.assertRaises(ValueError):a.structural('hyprpaper/obsidian.png',b'invalid')
        self.assertEqual(manifest['files']['hyprpaper/obsidian.png']['component'],'hyprpaper')

    def test_missing_background_components_are_started(self):
        env={'XDG_RUNTIME_DIR':'/run/user/1000','WAYLAND_DISPLAY':'wayland-1','HYPRLAND_INSTANCE_SIGNATURE':'unit','DBUS_SESSION_BUS_ADDRESS':'unix:path=/run/user/1000/bus'}
        with patch.object(a,'session',return_value=(env,'selected')),patch.object(a,'processes',return_value=[]),patch.object(a,'user_processes',return_value=[]),patch.object(a,'start_background',side_effect=lambda name,env:name+': started'):
            messages=a.reload_components(['waybar','hyprpaper','mako'],only_missing=True)
        self.assertTrue(any('waybar' in line and 'started' in line for line in messages))
        self.assertTrue(any('hyprpaper' in line and 'started' in line for line in messages))
        self.assertTrue(any('mako' in line and 'started' in line for line in messages))

    def test_managed_desktop_scripts_are_approved(self):
        manifest,files=common.build('vm')
        a.validate_manifest(manifest)
        self.assertIn('hypr/scripts/power-menu.sh',files)
        self.assertEqual(manifest['files']['hypr/scripts/power-menu.sh']['mode'],0o755)
