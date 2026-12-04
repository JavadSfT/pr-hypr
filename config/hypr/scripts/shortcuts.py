#!/usr/bin/env python3
"""Display the active Hyprland session's described keyboard bindings."""

import json
import subprocess


MODIFIERS = (
    (64, "Super"), (4, "Ctrl"), (8, "Alt"), (1, "Shift"),
    (2, "Caps Lock"), (16, "Mod2"), (32, "Mod3"), (128, "Mod5"),
)


def main():
    try:
        result = subprocess.run(
            ["hyprctl", "-j", "binds"], capture_output=True, text=True, check=True, timeout=3,
        )
        bindings = json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        bindings = []

    rows = []
    for binding in bindings:
        key = binding["key"]
        description = " ".join(binding["description"].split())
        if not description or binding.get("mouse") or key.lower().startswith("mouse"):
            continue
        if not key:
            if not binding["keycode"]:
                continue
            key = f'Code {binding["keycode"]}'
        elif key.islower():
            key = key.replace("_", " ").title()
        names = [name for mask, name in MODIFIERS if binding["modmask"] & mask]
        rows.append(" + ".join([*names, key]) + "    " + description)

    subprocess.run(
        ["wofi", "--dmenu", "--prompt", "Shortcuts", "--width", "730", "--height", "475"],
        input="\n".join(rows or ["No described keyboard shortcuts found."]) + "\n",
        text=True, stdout=subprocess.DEVNULL, check=False,
    )


if __name__ == "__main__":
    main()
