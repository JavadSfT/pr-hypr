#!/usr/bin/env bash
set -euo pipefail
choice=$(printf '%s\n' 'Cancel' 'Lock' 'Log out' 'Reboot' 'Power off' | wofi --dmenu --prompt 'Session' --width 360 --height 280) || exit 0
case "${choice}" in
Cancel | '') exit 0 ;;
Lock) exec hyprlock ;;
'Log out' | Reboot | 'Power off')
    confirmation=$(printf '%s\n' 'Cancel' 'Confirm' | wofi --dmenu --prompt "${choice}?" --width 360 --height 180) || exit 0
    [[ "${confirmation}" == Confirm ]] || exit 0
    case "${choice}" in
    'Log out') exec hyprctl dispatch 'hl.dsp.exit()' ;;
    Reboot) exec systemctl reboot ;;
    'Power off') exec systemctl poweroff ;;
    *) exit 2 ;;
    esac
    ;;
*) exit 2 ;;
esac
