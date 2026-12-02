-- Preserve tiling when clients request maximization.
hl.window_rule({ name = "framework-suppress-maximize", match = { class = ".*" }, suppress_event = "maximize" })
