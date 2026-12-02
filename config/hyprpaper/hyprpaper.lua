-- Framework Lua source; make theme renders hyprpaper.conf for the daemon.
return function(theme)
    -- Keep wallpaper selection opt-in until a local, licensed image is chosen.
    return [[# Neutral baseline: no wallpaper selected.
ipc = 1
splash = false
]]
end
