-- Startup only: configuration reloads must not spawn duplicate daemons.
hl.on("hyprland.start", function()
    for _, cmd in ipairs({
        'waybar --config "$HOME/.config/waybar/config" --style "$HOME/.config/waybar/style.css"',
        'mako --config "$HOME/.config/mako/config"',
        'bash "$HOME/.config/hypr/scripts/wallpaper.sh"',
        'python3 "$HOME/.config/hypr/scripts/session-layout.py" watch',
        'nm-applet --indicator',
        '/usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1',
    }) do
        hl.exec_cmd(cmd)
    end
end)
-- Idle locking remains opt-in; a theme deployment never starts a lock/suspend policy.
