local motion = {
    vm = { enabled = true, blur = false, shadow = false, size = 4, passes = 2 },
    performance = { enabled = false, blur = false, shadow = false, size = 4, passes = 2 },
    reduced = { enabled = false, blur = true, shadow = true, size = 6, passes = 2 },
    balanced = { enabled = true, blur = true, shadow = true, size = 6, passes = 2 },
    cinematic = { enabled = true, blur = true, shadow = true, size = 6, passes = 3 },
}

-- Durations are in deciseconds. Keep keyboard-driven geometry changes short.
local desktop_leaves = {
    { leaf = "windows", speed = 2.0 },
    { leaf = "windowsIn", speed = 2.5, style = "popin 92%" },
    { leaf = "windowsOut", speed = 1.6, style = "popin 96%", curve = "void_exit" },
    { leaf = "windowsMove", speed = 1.2 },
    { leaf = "border", speed = 1.5 },
    { leaf = "layers", speed = 1.8, style = "fade" },
    { leaf = "layersIn", speed = 2.0, style = "fade" },
    { leaf = "layersOut", speed = 1.3, style = "fade", curve = "void_exit" },
}

return function(name)
    local mode = assert(motion[name], "Unknown motion preset: " .. tostring(name))
    hl.config({
        animations = { enabled = mode.enabled },
        decoration = {
            blur = { enabled = mode.blur, size = mode.size, passes = mode.passes, brightness = 0.82 },
            shadow = { enabled = mode.shadow },
        },
    })
    if not mode.enabled then return end

    hl.curve("void_ease", { type = "bezier", points = {{0.22, 1}, {0.36, 1}} })
    hl.curve("void_exit", { type = "bezier", points = {{0.40, 0}, {0.65, 1}} })

    local vm = name == "vm"
    local scale = name == "cinematic" and 1.25 or 1
    for _, animation in ipairs(desktop_leaves) do
        hl.animation({
            leaf = animation.leaf, enabled = not vm, speed = animation.speed * scale,
            bezier = animation.curve or "void_ease", style = animation.style,
        })
    end
    hl.animation({ leaf = "fade", enabled = true, speed = 1.5 * scale, bezier = "void_ease" })
    hl.animation({
        leaf = "workspaces", enabled = true, speed = vm and 1.5 or 2.4 * scale,
        bezier = "void_ease", style = vm and "fade" or "slidefade 16%",
    })
    hl.animation({
        leaf = "specialWorkspace", enabled = true, speed = vm and 1.5 or 2.1 * scale,
        bezier = "void_ease", style = vm and "fade" or "slidefadevert 12%",
    })
end
