#!/usr/bin/env bash
set -euo pipefail
# Triggered only by an explicit keybinding or menu action.
shot_dir="${XDG_PICTURES_DIR:-${HOME}/Pictures}/Screenshots"
mkdir -p -- "${shot_dir}"
shot_file=$(mktemp --suffix=.png "${shot_dir}/shot-XXXXXXXX")
if grim "${shot_file}"; then
    command -v wl-copy >/dev/null && wl-copy --type image/png <"${shot_file}"
    printf 'Saved %s\n' "${shot_file}"
else
    rm -f -- "${shot_file}"
    exit 1
fi
