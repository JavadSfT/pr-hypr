-- Run with Lua 5.3+: lua render-component.lua SOURCE.lua < theme-table
-- Sources return a function(theme) that produces the component's native config.
local theme_chunk = assert(load(io.read("*a"), "theme tokens", "t", {}))
local theme = theme_chunk()
assert(type(theme) == "table", "Expected theme token table")
local environment = {
    string = string, math = math, table = table,
    ipairs = ipairs, pairs = pairs, tonumber = tonumber, tostring = tostring,
    type = type, assert = assert, error = error,
}
local source = assert(loadfile(assert(arg[1], "Missing Lua source"), "t", environment))
local configure = source()
assert(type(configure) == "function", "Lua source must return function(theme)")
local output = configure(theme)
assert(type(output) == "string", "Component configuration must be a string")
io.write(output)
