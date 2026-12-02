-- Framework Lua source; this does not start hypridle or trigger a lock.
return function(theme)
    -- No listeners: locking/suspension policies remain opt-in.
    return [[general {
    lock_cmd = hyprlock
    before_sleep_cmd =
    after_sleep_cmd =
}
]]
end
