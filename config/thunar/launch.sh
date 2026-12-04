#!/usr/bin/env bash
set -euo pipefail

# Apply only the reviewed visual preferences through Thunar's supported API.
# Never replace the user's xfconf channel or touch bookmarks and file actions.
if command -v xfconf-query >/dev/null 2>&1; then
    while read -r property type value; do
        if ! xfconf-query --channel thunar --property "/${property}" --create --type "${type}" --set "${value}"; then
            printf 'Could not apply Thunar preference: %s\n' "${property}" >&2
        fi
    done <<'PREFERENCES'
last-view string ThunarIconView
last-icon-view-zoom-level string THUNAR_ZOOM_LEVEL_150_PERCENT
last-window-width int 1100
last-window-height int 720
last-menubar-visible bool false
last-statusbar-visible bool true
misc-folders-first bool true
misc-text-beside-icons bool false
PREFERENCES
else
    printf 'Thunar visual preferences skipped: xfconf-query is unavailable.\n' >&2
fi
exec thunar "$@"
