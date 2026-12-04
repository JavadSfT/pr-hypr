#!/usr/bin/env bash
set -euo pipefail

data_dir="${HOME}/.config/pr-hypr/vscode"
for editor in code code-oss codium; do
    if command -v "${editor}" >/dev/null 2>&1; then
        exec "${editor}" --user-data-dir "${data_dir}" --extensions-dir "${data_dir}/extensions" "$@"
    fi
done

message="VS Code is unavailable. The VOID launcher needs code, code-oss or codium on PATH."
printf '%s\n' "${message}" >&2
if command -v hyprctl >/dev/null 2>&1; then
    hyprctl notify -1 4500 'rgb(f08c96)' "${message}" >/dev/null || true
fi
exit 127
