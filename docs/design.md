# VOID desktop

VOID is PR-HYPR’s single theme. It combines near-black surfaces, muted crimson focus accents, an original eclipse wallpaper and restrained philosophical text. Waybar, Wofi, Mako, Kitty, Hyprland, Hyprlock, GTK and the system UI share the same design.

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

## Kitty and motion

Kitty 0.50.1+ shows Fastfetch with its built-in Arch logo and a random VOID phrase before opening a default interactive shell. Programs explicitly passed to Kitty keep their existing startup behavior. Set `PR_HYPR_FASTFETCH=0` in Kitty’s launch environment to bypass the introduction, or `PR_HYPR_GREETING=0` to keep only Fastfetch.

The machine profiles choose balanced motion on workstations and VM motion on guests. To opt in to another preset, invoke the existing preset module from `~/.config/hypr/local.lua`:

```lua
local set_motion = dofile(os.getenv("HOME") .. "/.config/hypr/modules/animations.lua")
set_motion("reduced")
```

Available presets are `balanced`, `cinematic`, `reduced`, `performance`, and `vm`. Cinematic increases blur quality. Reduced disables animation. Performance disables animation, blur and shadows. VM uses brief fades with blur and shadows disabled. The preview has its own motion control and respects the operating system's reduced-motion preference.

The [system UI guide](system-ui.md) covers the matching login and splash.
