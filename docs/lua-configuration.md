# Lua configuration workflow

The project contains two kinds of Lua configuration:

| Source | Runtime output | Consumer |
|---|---|---|
| `config/hypr/hyprland.lua`, modules and profile.lua | Same Lua files | Hyprland's native Lua API |
| `config/hyprpaper/hyprpaper.lua` | `config/hyprpaper/hyprpaper.conf` | Hyprpaper's native Hyprlang parser |
| `config/hypridle/hypridle.lua` | `config/hypridle/hypridle.conf` | Hypridle's native Hyprlang parser |
| `config/hyprlock/hyprlock.lua` | `config/hyprlock/hyprlock.conf` | Hyprlock's native Hyprlang parser |

`config/hypr/hyprland.lua` is the Arch entrypoint and defines load order. Under `config/hypr/modules/`, `monitors.lua` handles outputs, `general.lua` sets the Dwindle layout, `windows.lua` defines window and layer rules, `workspaces.lua` contains workspace policy and navigation, and `keybindings.lua` contains desktop and window commands. The selected profile configures animation and any target-specific display mode. The framework loads the user-owned `~/.config/hypr/local.lua` last. Waybar displays workspace state, and Hyprland handles navigation from the keyboard.

The latter three Lua files are real framework configuration source functions, not native daemon entrypoints. Each returns a function receiving the semantic theme table and producing native configuration text. Hyprlock uses `theme.background`, `surface`, `border` and `foreground` to keep visual tokens centralized. The shared renderer is `scripts/lib/render-component.lua`. Existing desktop policy is preserved: no selected wallpaper, no idle listeners/autostart, and no automatic screen lock.

Edit the Lua sources rather than generated `.conf` files. On Ubuntu, explicitly install the interpreter if needed:

```bash
sudo apt install lua5.4
make generate
make check
make test
```

`make theme` is an alias for the same generation workflow. An explicit trusted interpreter can be selected with `LUA=/path/to/lua make generate`. Supported interpreters are Lua 5.3+; LuaJIT/5.1 is not supported by this renderer. No Python packages are needed. The Arch target's existing `lua` manifest entry remains unchanged.

The generated files are checked into version control and carry source/renderer/theme/body hashes in comments. Local validation rejects changed sources, stale theme values or edited native output and tells you to regenerate. Check/plan/sync do not execute generator sources and can operate without a host Lua interpreter when artifacts are current. To reproduce and compare outputs, run generation and inspect the diff. If any Lua source fails to load, errors, returns a non-string or exceeds five seconds, generation fails before writing any generated files.

Only native outputs deploy for Hyprpaper/Hypridle/Hyprlock; their generator `.lua` files are not sent to component runtime directories. Hyprland's own Lua modules still deploy and are syntax/native-validated normally. Safe reload/manual restart rules remain unchanged. The root `./dev.sh` / `make dev` watcher regenerates stale source outputs automatically before sync, using the local Lua interpreter when needed. Direct CLI watchers without --generate block source changes until `make generate` updates artifacts. It never installs an interpreter or starts a lock/suspend action.

Sources execute in a restricted environment without os/io/require. Treat repository code as trusted infrastructure; this is not a hardened sandbox for hostile code. Runtime acceptance of generated `.conf` settings still needs component/live-target testing.
