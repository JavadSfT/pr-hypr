local motion = {
    vm = { enabled = true, blur = false, shadow = false, size = 4, passes = 2 },
    performance = { enabled = false, blur = false, shadow = false, size = 4, passes = 2 },
    reduced = { enabled = false, blur = true, shadow = true, size = 6, passes = 2 },
    balanced = { enabled = true, blur = true, shadow = true, size = 6, passes = 2 },
    cinematic = { enabled = true, blur = true, shadow = true, size = 6, passes = 3 },
}

-- Durations are in deciseconds. Separate geometry, opacity and exit timing.
local desktop_leaves = {
    { leaf = "windows", speed = 2.8, vm = true },
    { leaf = "windowsIn", speed = 3.4, style = "popin 90%", spring = true, vm = true, vm_speed = 2.0, vm_style = "popin 98%" },
    { leaf = "windowsOut", speed = 1.6, style = "popin 96%", curve = "void_exit", vm = true, vm_speed = 1.2 },
    { leaf = "windowsMove", speed = 1.8, curve = "void_move" },
    { leaf = "border", speed = 2.0 },
    { leaf = "layers", speed = 2.0, style = "fade" },
    { leaf = "layersIn", speed = 2.2, style = "fade" },
    { leaf = "layersOut", speed = 1.3, style = "fade", curve = "void_exit" },
    { leaf = "fade", speed = 1.6, vm = true },
    { leaf = "fadeIn", speed = 1.4, vm = true },
    { leaf = "fadeOut", speed = 1.2, curve = "void_exit", vm = true },
    { leaf = "fadeSwitch", speed = 1.5, vm = true },
    { leaf = "fadeDim", speed = 1.8, vm = true },
    { leaf = "fadeLayersIn", speed = 1.3, vm = true },
    { leaf = "fadeLayersOut", speed = 1.0, curve = "void_exit", vm = true },
    { leaf = "fadePopupsIn", speed = 1.0, vm = true },
    { leaf = "fadePopupsOut", speed = 0.8, curve = "void_exit", vm = true },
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
    hl.curve("void_move", { type = "bezier", points = {{0.16, 1}, {0.30, 1}} })
    hl.curve("void_exit", { type = "bezier", points = {{0.40, 0}, {1, 1}} })
    hl.curve("void_spring", {
        type = "spring", mass = 1,
        stiffness = name == "cinematic" and 230 or 280,
        damping = name == "cinematic" and 23 or 28,
    })

    local vm = name == "vm"
    local scale = name == "cinematic" and 1.15 or 1
    for _, animation in ipairs(desktop_leaves) do
        local spring = not vm and animation.spring
        hl.animation({
            leaf = animation.leaf, enabled = not vm or animation.vm == true,
            speed = vm and (animation.vm_speed or animation.speed) or animation.speed * scale,
            bezier = not spring and (animation.curve or "void_ease") or nil,
            spring = spring and "void_spring" or nil,
            style = vm and (animation.vm_style or animation.style) or animation.style,
        })
    end
    hl.animation({
        leaf = "workspaces", enabled = true, speed = vm and 1.5 or 3.2 * scale,
        bezier = "void_move", style = vm and "fade" or "slidefade 14%",
    })
    hl.animation({
        leaf = "specialWorkspace", enabled = true, speed = vm and 1.5 or 2.8 * scale,
        bezier = "void_move", style = vm and "fade" or "slidefadevert 10%",
    })
end
