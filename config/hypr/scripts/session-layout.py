"""Reopen the previous numbered workspace layout for Kitty after a cold login."""

import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time


WORKSPACES = range(1, 11)
MAX_TERMINALS = 32


def command(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=3).stdout.strip()


def query(name):
    return json.loads(command("hyprctl", "-j", name))


def dispatch(action):
    if command("hyprctl", "dispatch", "hl.dsp." + action) != "ok":
        raise RuntimeError("Hyprland refused a layout action")


def workspace(value):
    return type(value) is int and value in WORKSPACES


def kitty_directory(pid):
    if type(pid) is int and pid > 0:
        process = Path("/proc") / str(pid)
        try:
            if process.stat().st_uid == os.getuid() and (process / "comm").read_text().strip() == "kitty":
                children = (process / "task" / str(pid) / "children").read_text().split()
                for child in children:
                    try:
                        cwd = (Path("/proc") / child / "cwd").resolve(strict=True)
                        if cwd.is_dir():
                            return str(cwd)
                    except OSError:
                        continue
        except OSError:
            pass
    return str(Path.home())


def snapshot():
    terminals = []
    for window in query("clients"):
        number = window["workspace"].get("id")
        if window.get("class") != "kitty" or window.get("floating") or window.get("hidden") or not workspace(number):
            continue
        terminals.append({
            "workspace": number, "rect": window["at"] + window["size"],
            "cwd": kitty_directory(window.get("pid")),
        })
    terminals.sort(key=lambda terminal: (terminal["workspace"], terminal["rect"], terminal["cwd"]))
    active = query("activeworkspace").get("id")
    return {"version": 1, "active": active if workspace(active) else 1, "terminals": terminals[:MAX_TERMINALS]}


def valid_snapshot(data):
    if not isinstance(data, dict) or data.get("version") != 1 or not workspace(data.get("active")):
        return False
    terminals = data.get("terminals")
    return isinstance(terminals, list) and len(terminals) <= MAX_TERMINALS and all(
        isinstance(terminal, dict) and workspace(terminal.get("workspace"))
        and isinstance(rect := terminal.get("rect"), list) and len(rect) == 4
        and all(type(value) is int and abs(value) <= 100000 for value in rect)
        and min(rect[2:]) > 0
        and isinstance(cwd := terminal.get("cwd"), str) and cwd.startswith("/")
        and len(cwd) <= 4096 and "\x00" not in cwd
        for terminal in terminals
    )


def read_snapshot(path):
    try:
        with path.open() as stream:
            data = json.loads(stream.read(1024 * 1024))
        if valid_snapshot(data):
            return data
    except (OSError, ValueError):
        pass
    return None


def write_snapshot(path, data):
    if not valid_snapshot(data):
        raise ValueError("Invalid desktop layout snapshot")
    stream = tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            json.dump(data, stream)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def launch_kitty(cwd):
    directory = Path(cwd)
    if not directory.is_dir():
        directory = Path.home()
    process = subprocess.Popen(
        ["kitty", "--directory", str(directory)], env=dict(os.environ, PR_HYPR_FASTFETCH="0"),
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and process.poll() is None:
        for window in query("clients"):
            address = window.get("address", "")
            if window.get("pid") == process.pid and re.fullmatch(r"0x[0-9a-fA-F]+", address):
                return address
        time.sleep(0.1)
    raise RuntimeError("A restored Kitty window did not appear")


def split_tree(terminals):
    if len(terminals) == 1:
        return terminals[0]["cwd"]
    for axis, direction in enumerate(("r", "d")):
        ordered = sorted(terminals, key=lambda terminal: terminal["rect"][axis])
        start = ordered[0]["rect"][axis]
        end = max(item["rect"][axis] + item["rect"][axis + 2] for item in ordered)
        edge = start
        for index, item in enumerate(ordered[:-1], 1):
            rect = item["rect"]
            edge = max(edge, rect[axis] + rect[axis + 2])
            next_start = ordered[index]["rect"][axis]
            if edge <= next_start:
                # The center of the gap approximates the original split boundary.
                ratio = (edge + next_start - 2 * start) / (end - start)
                return direction, max(0.1, min(1.9, ratio)), split_tree(ordered[:index]), split_tree(ordered[index:])
    # Overlapping or animated geometry still preserves the workspace and every shell.
    return "r", 1, terminals[0]["cwd"], split_tree(terminals[1:])


def first_directory(tree):
    while isinstance(tree, tuple):
        tree = tree[2]
    return tree


def restore_splits(tree, anchor):
    if isinstance(tree, tuple):
        direction, ratio, left, right = tree
        dispatch(f'focus({{ window = "address:{anchor}" }})')
        dispatch(f'layout("preselect {direction}")')
        try:
            other = launch_kitty(first_directory(right))
        finally:
            dispatch('layout("preselect n")')
        dispatch(f'focus({{ window = "address:{anchor}" }})')
        dispatch(f'layout("splitratio {ratio:.4g} exact")')
        restore_splits(left, anchor)
        restore_splits(right, other)


def restore(data):
    for number in WORKSPACES:
        terminals = [terminal for terminal in data["terminals"] if terminal["workspace"] == number]
        if terminals:
            dispatch(f"focus({{ workspace = {number} }})")
            tree = split_tree(terminals)
            restore_splits(tree, launch_kitty(first_directory(tree)))
    dispatch(f'focus({{ workspace = {data["active"]} }})')


def shutdown_started():
    return command(
        "busctl", "--system", "--timeout=1s", "get-property", "org.freedesktop.login1",
        "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "PreparingForShutdown",
    ) != "b false"


def watch(path, saved):
    pending = None
    while not shutdown_started():
        current = snapshot()
        # A transient snapshot during animation or closing windows should not replace a stable one.
        if current == pending and current != saved:
            write_snapshot(path, current)
            saved = current
        pending = current
        time.sleep(1)


def main(mode):
    signature = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    instances = query("instances")
    if not signature or [entry["instance"] for entry in instances] != [signature]:
        raise RuntimeError("Desktop layout requires one active Hyprland session")

    home = Path.home().resolve()
    state = Path(os.environ.get("XDG_STATE_HOME") or home / ".local/state").resolve()
    if not state.is_relative_to(home):
        raise RuntimeError("Desktop layout state must stay within HOME")
    path = state / "hypr-framework" / "desktop-layout.json"
    if not path.resolve().is_relative_to(home):
        raise RuntimeError("Desktop layout state must stay within HOME")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)

    if mode == "save":
        write_snapshot(path, snapshot())
        return
    fd = os.open(path.with_suffix(".lock"), os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        saved = read_snapshot(path)
        if saved and not query("clients"):
            try:
                restore(saved)
            except (OSError, RuntimeError, subprocess.SubprocessError):
                sys.exit("Desktop layout restoration stopped. The saved layout is still available.")
        watch(path, saved)


if __name__ == "__main__":
    if sys.argv[1:] not in (["watch"], ["save"]):
        sys.exit("Usage: session-layout.py watch|save")
    try:
        main(sys.argv[1])
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError):
        sys.exit("Desktop layout could not be saved or restored. Check the Hyprland session.")
