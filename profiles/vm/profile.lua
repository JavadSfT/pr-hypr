-- A virtual display needs predictable logical size; no connector/resolution assumptions.
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = 1 })
hl.config({ animations = { enabled = false }, decoration = { blur = { enabled = false }, shadow = { enabled = false } } })
