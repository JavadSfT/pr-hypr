#!/usr/bin/env bash
set -euo pipefail
config="${HOME}/.config/wofi"
# Numeric results keep display markup separate from the action allowlist.
selection=$(printf '%s\n' \
    '<span font="DejaVu Sans 42">⚿</span>&#10;&#10;Lock' \
    '<span font="DejaVu Sans 42">⇥</span>&#10;&#10;Log out' \
    '<span font="DejaVu Sans 42">Ⅱ</span>&#10;&#10;Suspend' \
    '<span font="DejaVu Sans 42">⏻</span>&#10;&#10;Power off' \
    '<span font="DejaVu Sans 42">◴</span>&#10;&#10;Hibernate' \
    '<span font="DejaVu Sans 42">↻</span>&#10;&#10;Reboot' |
    wofi --dmenu --conf "${config}/power.conf" --style "${config}/power.css" --prompt 'Session') || exit 0
case "${selection}" in
0) choice=Lock ;;
1) choice='Log out' ;;
2) choice=Suspend ;;
3) choice='Power off' ;;
4) choice=Hibernate ;;
5) choice=Reboot ;;
'') exit 0 ;;
*) exit 2 ;;
esac
case "${choice}" in
Cancel | '') exit 0 ;;
Lock) exec hyprlock ;;
'Log out' | Suspend | Hibernate | Reboot | 'Power off')
    # Numeric mode disables Wofi's history so a past confirmation cannot become the default.
    confirmation=$(printf '%s\n' 'Cancel' 'Confirm' | wofi --dmenu --define dmenu-print_line_num=true --prompt "${choice}?" --width 400 --height 230) || exit 0
    [[ "${confirmation}" == 1 ]] || exit 0
    if [[ "${choice}" != Hibernate && "${choice}" != Suspend ]]; then
        python3 "${HOME}/.config/hypr/scripts/session-layout.py" save || true
    fi
    case "${choice}" in
    'Log out') exec hyprctl dispatch 'hl.dsp.exit()' ;;
    Suspend) exec systemctl suspend ;;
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
