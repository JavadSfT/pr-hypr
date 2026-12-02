-- Framework entrypoint; launch explicitly with Hyprland --config ~/.config/hypr/hyprland.lua.
local base = os.getenv("HOME") .. "/.config/hypr/"
for _, name in ipairs({"theme", "monitors", "environment", "input", "general", "decoration", "animations", "keybindings", "windows", "workspaces", "autostart"}) do
    dofile(base .. "modules/" .. name .. ".lua")
end
dofile(base .. "profile.lua")
-- This file is user-owned and never deployed or deleted.
local local_config = base .. "local.lua"
local f = io.open(local_config, "r")
if f then f:close(); dofile(local_config) end
