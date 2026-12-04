# VOID desktop

VOID is PR-HYPR’s single theme. It combines near-black surfaces, muted crimson focus accents, an original eclipse wallpaper and restrained philosophical text. Waybar, Wofi, Mako, Kitty, VS Code, Hyprland, Hyprlock, GTK and the system UI share the same design.

```bash
bin/pr-hypr theme info
bin/pr-hypr theme validate
make theme
make preview
```

Open the printed preview path in a local browser. Its desktop, console login, boot splash and other component views are simulations. The preview works offline and provides display proportions, opacity, motion and palette controls.

Edit `themes/default/theme.conf` to change semantic colors, opacity, radius and typography. The source wallpaper and boot mark are editable SVGs next to the palette. The native PNGs are checked in and delivered with the managed files. Use `make theme` after palette or text edits. Inspect managed changes with `make plan` before applying them. Use `make backups` and `make rollback` for target recovery.

Edit `themes/messages/en.json` for English phrases. Native prompts use the first entry and accept plain ASCII text. A `themes/default/messages.json` file can override categories or disable decorative phrases without affecting authentication prompts. Localized files such as `themes/messages/fa.json` affect the message CLI.

```bash
bin/pr-hypr message terminal --random
```

## Dark glass

The palette's `glass_opacity` controls Kitty's background and the painted surfaces of Waybar, Wofi and Mako. The default 84% opacity lets more of the wallpaper show through. Kitty draws its foreground text at full opacity. Waybar and Wofi use a near-black gradient and a fine crimson top edge. The `opacity` token controls general window opacity.

The [VOID editor](configuration.md#vs-code) styles the title bar, activity and status bars, Explorer, tabs, Command Palette, integrated terminal, syntax and Git diff decorations with the same palette. Hyprland applies 90% opacity to focused VS Code windows and 86% to unfocused windows. Fullscreen windows use 100% opacity.

The workstation uses a darker blur behind translucent surfaces. The VM defaults to translucency with blur disabled. To try a single blur pass while keeping the VM's motion and shadow settings, add this to `~/.config/hypr/local.lua`:

```lua
hl.config({ decoration = { blur = { enabled = true, size = 4, passes = 1 } } })
```

## Kitty and motion

Kitty 0.50.1+ shows Fastfetch with its built-in Arch logo and a random VOID phrase before opening a default interactive shell. Programs explicitly passed to Kitty keep their existing startup behavior. Set `PR_HYPR_FASTFETCH=0` in Kitty’s launch environment to bypass the introduction, or `PR_HYPR_GREETING=0` to keep only Fastfetch.

Kitty's native shell integration distinguishes an idle prompt from a running command.
Closing an idle shell with Super+Q does not ask for confirmation. Foreground programs
(including a running Vim, SSH, or tmux session) and background jobs still require
confirmation through `confirm_os_window_close -1 count-background`. This setting
also protects other native window-close requests. It does not force-kill programs
or bypass an editor's own modified-buffer handling. New Kitty windows use the
updated setting; unsupported shells without prompt integration may still confirm.

The machine profiles choose balanced motion on workstations and VM motion on guests. To opt in to another preset, invoke the existing preset module from `~/.config/hypr/local.lua`:

```lua
local set_motion = dofile(os.getenv("HOME") .. "/.config/hypr/modules/animations.lua")
set_motion("reduced")
```

| Preset | Motion |
|---|---|
| Balanced | Windows open with a lightly damped 340 ms spring and close in 160 ms. Keyboard moves and resizes use a separate 180 ms easing curve. Opacity enters faster than geometry. Workspaces slide and fade horizontally over 320 ms; the scratchpad enters vertically over 280 ms. Layers and popups have separate short opacity transitions. |
| Cinematic | Balanced transitions run 15% longer, with a slightly softer spring and three blur passes. |
| VM | Windows open with a subtle 200 ms scale transition and close in 120 ms. Workspace and scratchpad changes use short fades. Animated moves/resizes, layer geometry, border transitions, blur and shadows stay disabled. |
| Reduced | Animation is disabled. Blur and shadows remain available. |
| Performance | Animation, blur and shadows are disabled. |

The preview has its own motion control and respects the operating system's reduced-motion preference. The compositor uses the native [Hyprland 0.57 animation tree](https://wiki.hypr.land/0.57.0/configuring/core/animations/).

## Hyprland configurations reviewed

The desktop prioritizes keyboard access to window geometry, workspaces, monitors and session controls. Descriptions come from the active Hyprland bindings and are searchable with the packaged Wofi launcher. Motion settings use the existing machine profiles.

| Project | Pattern reviewed |
|---|---|
| [Omarchy](https://github.com/basecamp/omarchy/blob/HEAD/default/hypr/bindings/tiling.lua) | Native keyboard resizing, window cycling and monitor navigation. |
| [JaKooLit Hyprland-Dots](https://github.com/JaKooLit/Hyprland-Dots/blob/HEAD/config/hypr/configs/Keybinds.conf) | Described shortcuts and a searchable keybind command. |
| [HyDE](https://github.com/HyDE-Project/HyDE/blob/HEAD/Configs/.local/share/hypr/lua/animations/fast.lua) | Separate curves for window and workspace transitions. |
| [end-4 dots-hyprland](https://github.com/end-4/dots-hyprland/blob/HEAD/dots/.config/hypr/hyprland/keybinds.lua) | Described window navigation with arrow keys and separate shell actions. |
| [Caelestia](https://github.com/caelestia-dots/caelestia/blob/HEAD/hypr/hyprland/animations.lua) | Separate acceleration and deceleration for opening and closing motion. |
| [ML4W](https://github.com/mylinuxforwork/dotfiles/blob/HEAD/dotfiles/.config/hypr/conf/keybindings/default.lua) | Shortcut descriptions attached directly to Lua bindings. |
| [Ax-Shell](https://github.com/Axenide/Ax-Shell/blob/HEAD/utils/global_keybinds.py) | Keyboard entry points for shell controls on the focused monitor. |
| [nwg-shell](https://github.com/nwg-piotr/nwg-shell/blob/HEAD/nwg_shell/skel/config/hypr/hyprland.conf) | Direct keyboard access to layout actions and full-screen capture. |
| [SolDoesTech Hyprland](https://github.com/soldoestech/hyprland/blob/HEAD/hypr/hyprland.conf) | Directional focus and configurable window opening and closing. |
| [flick0 dotfiles](https://github.com/flick0/dotfiles/blob/HEAD/config/hypr/land/binds.conf) | Directional focus, keyboard centering, and direct application shortcuts. |

The [system UI guide](system-ui.md) covers the matching login and splash.
