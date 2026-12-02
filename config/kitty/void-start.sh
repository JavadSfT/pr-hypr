#!/usr/bin/env bash
# Keep Kitty's original program, environment, cwd and shell integration.
if [[ -t 1 ]]; then
    preset="${HOME}/.config/fastfetch/pr-hypr.json"
    if command -v fastfetch >/dev/null 2>&1 && [[ -r ${preset} ]]; then
        fastfetch --config "${preset}"
    fi
    messages="${HOME}/.config/hypr/scripts/terminal-messages.txt"
    if [[ ${PR_HYPR_GREETING:-1} != 0 && -s ${messages} ]] &&
        command -v shuf >/dev/null 2>&1 && shuf -n 1 -- "${messages}"; then
        export PR_HYPR_GREETED=1
    fi
fi
exec -- "$@"
