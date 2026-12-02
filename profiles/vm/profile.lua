local set_motion = ...
-- A virtual display needs predictable logical size; no connector/resolution assumptions.
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = 1 })
set_motion("vm")
