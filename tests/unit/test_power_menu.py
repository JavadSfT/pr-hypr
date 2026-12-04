import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


MENU = Path(__file__).resolve().parents[2] / "config/hypr/scripts/power-menu.sh"


class PowerMenuTests(unittest.TestCase):
    def test_tiles_route_actions_and_require_confirmation(self):
        for selection, confirmation, expected in (
            ('0', 'Cancel', 'hyprlock\n'),
            ('1', 'Cancel', ''),
            ('2', 'Cancel', ''),
            ('2', 'Confirm', 'suspend\n'),
            ('3', 'Cancel', ''),
            ('3', 'Confirm', 'poweroff\n'),
            ('5', 'Confirm', 'reboot\n'),
            ('', 'Confirm', ''),
            ('unexpected', 'Confirm', ''),
        ):
            with self.subTest(selection=selection, confirmation=confirmation), TemporaryDirectory() as home:
                root = Path(home)
                commands = {
                    'wofi': '''
cat > /dev/null
if [[ "$*" == *'--prompt Session'* ]]; then
    printf '%s\\n' "$SELECTION"
else
    if [[ "$CONFIRMATION" == Confirm ]]; then printf '1\\n'; else printf '0\\n'; fi
fi
''',
                    'systemctl': 'printf "%s\\n" "$*" >> "$HOME/actions"',
                    'hyprlock': 'printf "hyprlock\\n" >> "$HOME/actions"',
                }
                for name, body in commands.items():
                    command = root / name
                    command.write_text('#!/usr/bin/env bash\n' + body)
                    command.chmod(0o755)
                result = subprocess.run(['bash', str(MENU)], capture_output=True, timeout=5,
                                        env=dict(os.environ, HOME=home, PATH=f'{home}:{os.defpath}',
                                                 SELECTION=selection, CONFIRMATION=confirmation))
                actions = root / 'actions'
                self.assertEqual(actions.read_text() if actions.exists() else '', expected)
                if selection != 'unexpected':
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_hibernate_requires_confirmation_and_logind_support(self):
        for capability, confirmation, expected in (
            ("yes", "Confirm", "hibernate\n"),
            ("challenge", "Confirm", "hibernate\n"),
            ("yes", "Cancel", ""),
            ("na", "Confirm", ""),
        ):
            with self.subTest(capability=capability, confirmation=confirmation), TemporaryDirectory() as home:
                root = Path(home)
                commands = {
                    "wofi": """
if [[ "$*" == *"Hibernate unavailable"* || "$*" == *"Hibernate failed"* ]]; then
    printf '%s\n' "$*" >> "$HOME/notifications"
elif [[ "$*" == *"Hibernate?"* ]]; then
    if [[ "$CONFIRMATION" == Confirm ]]; then printf '1\n'; else printf '0\n'; fi
else
    cat > /dev/null
    printf '4\n'
fi
""",
                    "busctl": 'printf \'s "%s"\\n\' "$CAPABILITY"\n',
                    "systemctl": 'printf "%s\\n" "$*" >> "$HOME/actions"\n',
                }
                for name, body in commands.items():
                    command = root / name
                    command.write_text("#!/usr/bin/env bash\n" + body)
                    command.chmod(0o755)
                env = dict(os.environ, HOME=home, PATH=f"{home}:{os.defpath}",
                           CAPABILITY=capability, CONFIRMATION=confirmation)
                result = subprocess.run(["bash", str(MENU)], env=env, capture_output=True, timeout=5)
                actions = root / "actions"
                self.assertEqual(actions.read_text() if actions.exists() else "", expected)
                if capability == "na":
                    notification = root / "notifications"
                    self.assertTrue(notification.exists(), "The menu should report unavailable hibernation")
                    self.assertIn("Hibernate unavailable", notification.read_text())
                else:
                    self.assertEqual(result.returncode, 0, result.stderr)
