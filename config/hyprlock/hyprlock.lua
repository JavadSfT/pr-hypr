return function(theme)
    local function rgba(color) return "rgba(" .. color:sub(2) .. "ff)" end
    return string.format([[background {
    monitor =
    path = ~/.config/hyprpaper/obsidian.png
    color = %s
    blur_passes = 2
}
label {
    monitor =
    text = $TIME
    font_family = %s
    font_size = 72
    color = %s
    position = 0, 100
    halign = center
    valign = center
}
input-field {
    monitor =
    size = 300, 54
    position = 0, -40
    halign = center
    valign = center
    inner_color = %s
    outer_color = %s
    font_color = %s
    rounding = %d
    placeholder_text = Enter password
}
]], rgba(theme.background), theme.font_family, rgba(theme.foreground), rgba(theme.surface), rgba(theme.primary_accent), rgba(theme.foreground), theme.corner_radius)
end
