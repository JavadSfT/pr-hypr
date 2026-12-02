# Changelog

## Unreleased — Phase 01

Initial managed desktop framework, Lua baseline, deployment transactions, recovery, diagnostics, and local test suite. Live Arch verification pending.

### Lua component sources

Added Lua source functions for Hyprpaper, Hypridle and Hyprlock, a restricted Lua renderer, provenance-checked native outputs, and `make generate`. Hyprlock theme rendering moved from `.conf.in` to Lua. Native component runtime filenames remain compatible; generator-only Lua sources are excluded from deployment.

### One-command remote watcher

Added executable dev.sh, interactive shared SSH authentication per watcher run, temporary control-socket cleanup and automatic stale Lua/theme generation. make dev uses the same entrypoint. No passwords or machine-specific addresses are tracked. Removed the optional pending LICENSE file from deployment prerequisites so its absence does not block configuration validation.

### Local environment configuration

Moved personal default connection settings to ignored .env and added a placeholder .env.example. Default watcher/remote commands read .env safely; explicit named targets retain precedence. Added .env variant ignore rules and regression coverage. Password authentication remains interactive.
