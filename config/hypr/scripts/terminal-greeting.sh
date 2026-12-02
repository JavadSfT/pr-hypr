#!/usr/bin/env bash
# Source this file from an interactive Bash or Zsh startup file.
_pr_hypr_greet() {
    [[ $- == *i* && -t 1 && -z ${SSH_CONNECTION:-} && -z ${PR_HYPR_GREETED:-} ]] || return 0
    [[ ${PR_HYPR_GREETING:-1} != 0 && -s "${HOME}/.config/hypr/scripts/terminal-messages.txt" ]] || return 0
    command -v shuf >/dev/null 2>&1 || return 0
    if shuf -n 1 -- "${HOME}/.config/hypr/scripts/terminal-messages.txt"; then
        export PR_HYPR_GREETED=1
    fi
}
_pr_hypr_greet
unset -f _pr_hypr_greet
