-- Preserve tiling when clients request maximization.
hl.window_rule({ name = "framework-suppress-maximize", match = { class = ".*" }, suppress_event = "maximize" })

-- Kitty controls its background alpha and keeps foreground text solid.
hl.window_rule({
    name = "framework-kitty-opacity",
    match = { class = "kitty" },
    opacity = "1.0 override 1.0 override 1.0 override",
})

-- Keep the focused editor readable and give fullscreen previews full opacity.
hl.window_rule({
    name = "framework-vscode-glass",
    match = { class = "(?i)(code|code-oss|visual studio code|com[.]visualstudio[.]code(oss)?|codium|vscodium|com[.]vscodium[.]codium)" },
    opacity = "0.90 override 0.86 override 1.0 override",
})

-- Keep blur inside painted portions of these desktop layers.
hl.layer_rule({
    name = "framework-glass-layers",
    match = { namespace = "waybar|wofi|notifications" },
    blur = true,
    ignore_alpha = 0.2,
})
