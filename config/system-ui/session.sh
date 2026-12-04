#!/bin/sh
# greetd invokes this only after authentication, with the user's HOME.
set -eu
case ${HOME:-} in
/*) ;;
*)
    echo 'PR-HYPR: authenticated HOME must be absolute' >&2
    exit 1
    ;;
esac
config="${HOME}/.config/hypr/hyprland.lua"
if [ ! -r "${config}" ]; then
    echo 'PR-HYPR: deploy the managed Hyprland configuration before login' >&2
    exit 1
fi
exec /usr/bin/Hyprland --config "${config}"
