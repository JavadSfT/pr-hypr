-- The start event does not rerun these on configuration reload.
hl.on("hyprland.start", function()
    for _, cmd in ipairs({"waybar", "mako", "hyprpaper", "nm-applet --indicator", "/usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1"}) do
        hl.exec_cmd(cmd)
    end
end)
-- hypridle remains opt-in: start it manually after reviewing idle behavior.
