#!/usr/bin/env bash
set -euo pipefail
IFS= read -r backend <"${HOME}/.config/hyprpaper/backend"
case "${backend}" in
swaybg) exec swaybg -i "${HOME}/.config/hyprpaper/obsidian.png" -m fill ;;
hyprpaper) exec hyprpaper --config "${HOME}/.config/hyprpaper/hyprpaper.conf" ;;
*)
    printf 'Unsupported wallpaper backend\n' >&2
    exit 2
    ;;
esac
