import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[2]
LAUNCHER = ROOT / 'config/hypr/scripts/app-launcher.py'


class AppLauncherTests(unittest.TestCase):
    def test_passes_final_logical_dimensions_before_wofi_starts(self):
        for monitors, expected in (
            ([{'focused': True, 'width': 1920, 'height': 1080, 'scale': 1, 'transform': 0}], (1574, 691, 4)),
            ([{'focused': True, 'width': 2560, 'height': 1440, 'scale': 2, 'transform': 0}], (1049, 460, 4)),
            ([{'focused': True, 'width': 1920, 'height': 1080, 'scale': 1, 'transform': 1}], (885, 1228, 3)),
            ([{'focused': True, 'width': 640, 'height': 480, 'scale': 1, 'transform': 0}], (524, 307, 2)),
            ([{'focused': False, 'width': 3840, 'height': 2160, 'scale': 1},
              {'focused': True, 'width': 1280, 'height': 800, 'scale': 1}], (1049, 512, 4)),
            ([], (920, 600, 3)),
            ([{'focused': True, 'width': 1920, 'height': 1080, 'scale': 0}], (920, 600, 3)),
            ('invalid JSON', (920, 600, 3)),
        ):
            with self.subTest(monitors=monitors), TemporaryDirectory(prefix='void launcher ') as home:
                root = Path(home)
                for name, body in {
                    'hyprctl': '#!/bin/sh\nprintf "%s" "$MONITORS"\n',
                    'wofi': '#!/bin/sh\nprintf "%s\\n" "$@"\n',
                }.items():
                    command = root / name
                    command.write_text(body)
                    command.chmod(0o755)
                result = subprocess.run(
                    [sys.executable, str(LAUNCHER)], capture_output=True, text=True, timeout=5,
                    env=dict(os.environ, HOME=home, PATH=home,
                             MONITORS=monitors if isinstance(monitors, str) else json.dumps(monitors)),
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                args = result.stdout.splitlines()
                self.assertEqual(args[args.index('--width') + 1], str(expected[0]))
                self.assertEqual(args[args.index('--height') + 1], str(expected[1]))
                self.assertIn(f'columns={expected[2]}', args)
                self.assertIn(str(root / '.config/wofi/apps.conf'), args)
                self.assertIn(str(root / '.config/wofi/apps.css'), args)
                self.assertTrue(all('%' not in arg for arg in args))


if __name__ == '__main__':
    unittest.main()
