-- Framework entrypoint; launch explicitly with Hyprland --config ~/.config/hypr/hyprland.lua.
local base = os.getenv("HOME") .. "/.config/hypr/"
local modules = {
    "theme",
    "monitors",
    "environment",
    "input",
    "general",
    "decoration",
    "keybindings",
    "windows",
    "workspaces",
}
for _, name in ipairs(modules) do
    dofile(base .. "modules/" .. name .. ".lua")
end
local set_motion = dofile(base .. "modules/animations.lua")
assert(loadfile(base .. "profile.lua"))(set_motion)
dofile(base .. "modules/autostart.lua")
-- This file is user-owned and never deployed or deleted.
local local_config = base .. "local.lua"
local f = io.open(local_config, "r")
if f then f:close(); dofile(local_config) end
