local function launch(key, description, command)
    hl.bind(key, hl.dsp.exec_cmd(command), { description = description })
end

launch("SUPER + Return", "Open terminal", "kitty")
launch("SUPER + V", "Open Vim", "kitty vim")
launch("SUPER + SHIFT + V", "Open VS Code with the VOID theme", 'bash "$HOME/.config/pr-hypr/vscode/launch.sh"')
launch("SUPER + SHIFT + Return", "Show system overview",
    'kitty --hold fastfetch --config "$HOME/.config/fastfetch/pr-hypr.json"')
launch("SUPER + D", "Open application launcher", 'python3 "$HOME/.config/hypr/scripts/app-launcher.py"')
launch("SUPER + Space", "Open application launcher", 'python3 "$HOME/.config/hypr/scripts/app-launcher.py"')
launch("SUPER + R", "Run a command", "wofi --show run")
launch("SUPER + E", "Open file manager", 'bash "$HOME/.config/pr-hypr/thunar/launch.sh"')
launch("SUPER + L", "Lock session", "hyprlock")
launch("SUPER + Escape", "Open session menu", 'bash "$HOME/.config/hypr/scripts/power-menu.sh"')
launch("SUPER + O", "Open session menu", 'bash "$HOME/.config/hypr/scripts/power-menu.sh"')
launch("Print", "Save and copy screenshot", 'bash "$HOME/.config/hypr/scripts/screenshot.sh"')
launch("SUPER + SHIFT + P", "Save and copy screenshot", 'bash "$HOME/.config/hypr/scripts/screenshot.sh"')

launch("SUPER + F1", "Search keyboard shortcuts", 'python3 "$HOME/.config/hypr/scripts/shortcuts.py"')
launch("SUPER + SHIFT + F1", "Save desktop layout", 'python3 "$HOME/.config/hypr/scripts/session-layout.py" save')
launch("SUPER + F2", "Open audio settings", "pavucontrol")
launch("SUPER + F3", "Open network connections", "nm-connection-editor")
launch("SUPER + F4", "Open Bluetooth devices", "blueman-manager")
launch("SUPER + F5", "Restore last notification", "makoctl restore")
launch("SUPER + F6", "Dismiss notification", "makoctl dismiss")

hl.bind("SUPER + Q", hl.dsp.window.close(), { description = "Close window" })
hl.bind("ALT + Tab", hl.dsp.window.cycle_next(), { description = "Focus next window" })
hl.bind("ALT + SHIFT + Tab", hl.dsp.window.cycle_next({ next = false }), { description = "Focus previous window" })
hl.bind("SUPER + F", hl.dsp.window.fullscreen({ action = "toggle", mode = "fullscreen" }),
    { description = "Toggle fullscreen" })
hl.bind("SUPER + SHIFT + F", hl.dsp.window.fullscreen({ action = "toggle", mode = "maximized" }),
    { description = "Toggle maximize" })
hl.bind("SUPER + T", hl.dsp.window.float({ action = "toggle" }), { description = "Toggle floating window" })
hl.bind("SUPER + C", hl.dsp.window.center(), { description = "Center floating window" })
hl.bind("SUPER + J", hl.dsp.layout("togglesplit"), { description = "Toggle Dwindle split direction" })

-- Arrow keys cover focus, layout movement, precise resizing and floating placement.
for _, step in ipairs({
    { direction = "left", x = -24, y = 0 },
    { direction = "right", x = 24, y = 0 },
    { direction = "up", x = 0, y = -24 },
    { direction = "down", x = 0, y = 24 },
}) do
    local direction = step.direction
    local offset = { x = step.x, y = step.y, relative = true }
    hl.bind("SUPER + " .. direction, hl.dsp.focus({ direction = direction }),
        { description = "Focus window " .. direction })
    hl.bind("SUPER + SHIFT + " .. direction, hl.dsp.window.move({ direction = direction }),
        { description = "Move window " .. direction })
    hl.bind("SUPER + CTRL + " .. direction, hl.dsp.window.resize(offset),
        { description = "Resize window " .. direction, repeating = true })
    hl.bind("SUPER + ALT + " .. direction, hl.dsp.window.move(offset),
        { description = "Nudge floating window " .. direction, repeating = true })
end

-- Number-row alternatives work on keyboards with no multimedia keys.
for _, key in ipairs({ "XF86AudioRaiseVolume", "SUPER + equal" }) do
    hl.bind(key, hl.dsp.exec_cmd("wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+"),
        { description = "Raise volume", locked = true, repeating = true })
end
for _, key in ipairs({ "XF86AudioLowerVolume", "SUPER + minus" }) do
    hl.bind(key, hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"),
        { description = "Lower volume", locked = true, repeating = true })
end
for _, key in ipairs({ "XF86AudioMute", "SUPER + M" }) do
    launch(key, "Toggle audio mute", "wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle")
end
for _, key in ipairs({ "XF86AudioMicMute", "SUPER + SHIFT + M" }) do
    hl.bind(key, hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle"),
        { description = "Toggle microphone mute", locked = true })
end
hl.bind("XF86MonBrightnessUp", hl.dsp.exec_cmd("brightnessctl set 5%+"),
    { description = "Raise brightness", locked = true, repeating = true })
hl.bind("XF86MonBrightnessDown", hl.dsp.exec_cmd("brightnessctl set 5%-"),
    { description = "Lower brightness", locked = true, repeating = true })
launch("XF86AudioPlay", "Play or pause media", "playerctl play-pause")
hl.bind("XF86AudioNext", hl.dsp.exec_cmd("playerctl next"), { description = "Next track", locked = true })
hl.bind("XF86AudioPrev", hl.dsp.exec_cmd("playerctl previous"), { description = "Previous track", locked = true })
