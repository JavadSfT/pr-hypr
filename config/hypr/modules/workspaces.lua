-- Keep the main workspaces available when empty. Hyprland assigns outputs.
for workspace = 1, 5 do
    hl.workspace_rule({ workspace = tostring(workspace), persistent = true })
end

-- Use the full number row. Workspaces 6–10 are created on demand.
for workspace = 1, 10 do
    local key = workspace % 10
    hl.bind("SUPER + " .. key, hl.dsp.focus({ workspace = workspace }),
        { description = "Focus workspace " .. workspace })
    hl.bind("SUPER + SHIFT + " .. key, hl.dsp.window.move({ workspace = workspace }),
        { description = "Move window and follow to workspace " .. workspace })
    hl.bind("SUPER + CTRL + " .. key, hl.dsp.window.move({ workspace = workspace, follow = false }),
        { description = "Send window to workspace " .. workspace })
end

hl.bind("SUPER + Tab", hl.dsp.focus({ workspace = "previous_per_monitor" }),
    { description = "Return to previous workspace" })

for _, step in ipairs({
    { key = "Page_Up", offset = "-1", direction = "previous" },
    { key = "Page_Down", offset = "+1", direction = "next" },
}) do
    hl.bind("SUPER + " .. step.key, hl.dsp.focus({ workspace = "m" .. step.offset }),
        { description = "Focus " .. step.direction .. " workspace on this monitor" })
    hl.bind("SUPER + ALT + " .. step.key, hl.dsp.focus({ monitor = step.offset }),
        { description = "Focus " .. step.direction .. " monitor" })
    hl.bind("SUPER + ALT + SHIFT + " .. step.key, hl.dsp.window.move({ monitor = step.offset }),
        { description = "Move window to " .. step.direction .. " monitor" })
end

hl.bind("SUPER + S", hl.dsp.workspace.toggle_special("void"), { description = "Toggle VOID scratchpad" })
hl.bind("SUPER + SHIFT + S", hl.dsp.window.move({ workspace = "special:void" }),
    { description = "Send window to VOID scratchpad" })
