# Obsidian

A complete industrial dark desktop with gunmetal surfaces, cold steel accents, readable monospace typography and an original turbine hall wallpaper. Theme tokens are the single source of visual values. Edit theme.conf, then run make generate; dev.sh regenerates stale output automatically when a Lua interpreter is available.

Waybar uses a floating panel with a recessed workspace rail, a central clock and compact system indicators. Wofi, Mako, Kitty, Hyprlock and compositor borders share the same palette. The VM profile uses scale 1, no blur and no animations; the workstation profile enables subtle effects. The VM target can select a supported mode via `VM_DISPLAY_MODE`.

Framework Lua sources generate native Hyprpaper/Hypridle/Hyprlock configuration. Generated files record source/theme/renderer/body hashes; edit sources rather than outputs. See docs/design.md and docs/lua-configuration.md.
