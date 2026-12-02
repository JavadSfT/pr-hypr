-- Framework Lua source; make theme supplies the semantic color tokens.
return function(theme)
    local function rgba(color)
        return "rgba(" .. color:sub(2) .. "ff)"
    end
    return string.format([[background {
    monitor =
    color = %s
}
input-field {
    monitor =
    size = 280, 50
    position = 0, 0
    halign = center
    valign = center
    inner_color = %s
    outer_color = %s
    font_color = %s
}
]], rgba(theme.background), rgba(theme.surface), rgba(theme.border), rgba(theme.foreground))
end
