import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[2] / "config/hypr/scripts/session-layout.py"
SPEC = importlib.util.spec_from_file_location("session_layout", SCRIPT)
layout = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(layout)


class SessionLayoutTests(unittest.TestCase):
    def test_snapshot_keeps_kitty_geometry_and_active_workspace(self):
        windows = [
            {"class": "kitty", "pid": 42, "workspace": {"id": 3}, "floating": False,
             "at": [20, 70], "size": [500, 300], "title": "Private terminal output"},
            {"class": "other", "pid": 43, "workspace": {"id": 3}, "at": [530, 70], "size": [200, 300]},
            {"class": "kitty", "pid": 44, "workspace": {"name": "special:void"}},
        ]
        with patch.object(layout, "query", side_effect=[windows, {"id": 3}]), \
                patch.object(layout, "kitty_directory", return_value="/home/user/a b"):
            self.assertEqual(layout.snapshot(), {
                "version": 1, "active": 3,
                "terminals": [{"workspace": 3, "rect": [20, 70, 500, 300], "cwd": "/home/user/a b"}],
            })

    def test_restores_nested_splits_and_focus(self):
        with TemporaryDirectory(prefix="layout test ") as directory:
            data = {"version": 1, "active": 5, "terminals": [
                {"workspace": 3, "rect": rect, "cwd": directory}
                for rect in ([20, 20, 200, 200], [220, 20, 300, 100], [220, 120, 300, 100])
            ]}
            events = []
            addresses = iter(("0x11", "0x22", "0x33"))
            with patch.object(layout, "dispatch", side_effect=events.append), \
                    patch.object(layout, "launch_kitty", side_effect=lambda cwd: (
                        events.append(("kitty", cwd)) or next(addresses)
                    )):
                layout.restore(data)
            self.assertEqual(events, [
                "focus({ workspace = 3 })", ("kitty", directory),
                'focus({ window = "address:0x11" })', 'layout("preselect r")', ("kitty", directory),
                'layout("preselect n")', 'focus({ window = "address:0x11" })', 'layout("splitratio 0.8 exact")',
                'focus({ window = "address:0x22" })', 'layout("preselect d")', ("kitty", directory),
                'layout("preselect n")', 'focus({ window = "address:0x22" })', 'layout("splitratio 1 exact")',
                "focus({ workspace = 5 })",
            ])

    def test_shutdown_keeps_the_last_saved_snapshot(self):
        previous = {"active": 3, "terminals": [{"workspace": 3}]}
        closing = {"active": 3, "terminals": []}
        with patch.object(layout, "snapshot", return_value=closing), \
                patch.object(layout, "shutdown_started", side_effect=[False, True]), \
                patch.object(layout, "write_snapshot") as write, patch.object(layout.time, "sleep"):
            layout.watch(Path("layout.json"), previous)
        write.assert_not_called()


if __name__ == "__main__":
    unittest.main()
