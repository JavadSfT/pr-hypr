local motion = {
    vm = { enabled = true, blur = false, shadow = false, size = 4, passes = 2 },
    performance = { enabled = false, blur = false, shadow = false, size = 4, passes = 2 },
    reduced = { enabled = false, blur = true, shadow = true, size = 4, passes = 2 },
    balanced = { enabled = true, blur = true, shadow = true, size = 4, passes = 2 },
    cinematic = { enabled = true, blur = true, shadow = true, size = 6, passes = 3 },
}

return function(name)
    local mode = assert(motion[name], "Unknown motion preset: " .. tostring(name))
    hl.config({
        animations = { enabled = mode.enabled },
        decoration = {
            blur = { enabled = mode.blur, size = mode.size, passes = mode.passes },
            shadow = { enabled = mode.shadow },
        },
    })
    if not mode.enabled then return end

    hl.curve("void_ease", { type = "bezier", points = {{0.22, 1}, {0.36, 1}} })
    if name == "vm" then
        for _, leaf in ipairs({"windows", "border", "layers"}) do
            hl.animation({ leaf = leaf, enabled = false })
        end
        hl.animation({ leaf = "fade", enabled = true, speed = 1.4, bezier = "void_ease" })
        hl.animation({ leaf = "workspaces", enabled = true, speed = 1.6, bezier = "void_ease", style = "fade" })
        return
    end

    local scale = name == "cinematic" and 1.25 or 1
    local function animate(leaf, speed, style)
        hl.animation({ leaf = leaf, enabled = true, speed = speed * scale, bezier = "void_ease", style = style })
    end
    animate("windows", 2.4)
    animate("windowsIn", 2.8, "popin 93%")
    animate("windowsOut", 1.8, "popin 97%")
    animate("fade", 1.8)
    animate("border", 2.2)
    animate("layers", 2.0)
    animate("layersIn", 2.4, "fade")
    animate("layersOut", 1.5, "fade")
    animate("workspaces", 2.5, "fade")
end
