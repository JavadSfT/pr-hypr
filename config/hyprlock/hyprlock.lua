return function(theme)
    local function rgba(color) return "rgba(" .. color:sub(2) .. "ff)" end
    local phrase = ""
    if theme.lock_message ~= "" then
        phrase = string.format([[label {
    monitor =
    text = %s
    font_family = %s
    font_size = 13
    color = %s
    position = 0, 18
    halign = center
    valign = center
}
]], theme.lock_message, theme.font_family, rgba(theme.foreground))
    end
    return string.format([[animations {
    enabled = false
}
background {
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
label {
    monitor =
    text = cmd[update:60000] date "+%%A, %%d %%B"
    font_family = %s
    font_size = 15
    color = %s
    position = 0, 52
    halign = center
    valign = center
}
%sinput-field {
    monitor =
    size = 300, 54
    position = 0, -40
    halign = center
    valign = center
    inner_color = %s
    outer_color = %s
    font_color = %s
    fail_color = %s
    rounding = %d
    placeholder_text = Enter password
}
]], rgba(theme.background), theme.font_family, rgba(theme.foreground), theme.font_family, rgba(theme.foreground), phrase, rgba(theme.surface), rgba(theme.primary_accent), rgba(theme.foreground), rgba(theme.error), theme.corner_radius)
end
