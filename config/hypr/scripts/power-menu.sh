#!/usr/bin/env bash
set -euo pipefail
choice=$(printf '%s\n' 'Cancel' 'Lock' 'Log out' 'Hibernate' 'Reboot' 'Power off' | wofi --dmenu --prompt 'Session' --width 360 --height 320) || exit 0
case "${choice}" in
Cancel | '') exit 0 ;;
Lock) exec hyprlock ;;
'Log out' | Hibernate | Reboot | 'Power off')
    confirmation=$(printf '%s\n' 'Cancel' 'Confirm' | wofi --dmenu --prompt "${choice}?" --width 360 --height 180) || exit 0
    [[ "${confirmation}" == Confirm ]] || exit 0
    if [[ "${choice}" != Hibernate ]]; then
        python3 "${HOME}/.config/hypr/scripts/session-layout.py" save || true
    fi
    case "${choice}" in
    'Log out') exec hyprctl dispatch 'hl.dsp.exit()' ;;
    Hibernate)
        capability=$(busctl --system --timeout=3s call org.freedesktop.login1 \
            /org/freedesktop/login1 org.freedesktop.login1.Manager CanHibernate) || capability=
        case "${capability}" in
        's "yes"' | 's "challenge"')
            if systemctl hibernate; then
                exit 0
            fi
            title='Hibernate failed'
            detail='Check the systemd journal for the hibernate request.'
            ;;
        *)
            title='Hibernate unavailable'
            detail='Check swap, kernel support, and session permissions.'
            ;;
        esac
        printf '%s\n' "${detail}" | wofi --dmenu --prompt "${title}" --width 520 --height 140 >/dev/null || true
        exit 1
        ;;
    Reboot) exec systemctl reboot ;;
    'Power off') exec systemctl poweroff ;;
    *) exit 2 ;;
    esac
    ;;
*) exit 2 ;;
esac
