# Neutral baseline

`theme.conf` is JSON with semantic tokens. Run `make theme` after editing and `make check` to detect stale generated files. Templates live alongside component configuration as `*.in`; Hyprpaper, Hypridle and Hyprlock use `*.lua` source functions instead. `make theme` executes these through Lua 5.3+ and records source/theme/generator/output hashes in the generated native `.conf` files. Only rendered files deploy for those components; native Hyprland Lua deploys normally. All consumers appear in the component registry. Typography uses system monospace; no downloaded assets.
