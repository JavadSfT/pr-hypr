# Changelog

## Unreleased — Phase 01

Initial managed desktop framework, Lua baseline, deployment transactions, recovery, diagnostics, and local test suite. Live Arch verification pending.

### Lua component sources

Added Lua source functions for Hyprpaper, Hypridle and Hyprlock, a restricted Lua renderer, provenance-checked native outputs, and `make generate`. Hyprlock theme rendering moved from `.conf.in` to Lua. Native component runtime filenames remain compatible; generator-only Lua sources are excluded from deployment.

### One-command remote watcher

Added executable dev.sh, interactive shared SSH authentication per watcher run, temporary control-socket cleanup and automatic stale Lua/theme generation. make dev uses the same entrypoint. No passwords or machine-specific addresses are tracked. License-file presence is not a deployment prerequisite; configuration validation remains independent of licensing documentation.

### Local environment configuration

Moved personal default connection settings to ignored .env and added a placeholder .env.example. Default watcher/remote commands read .env safely; explicit named targets retain precedence. Added .env variant ignore rules and regression coverage. Password authentication remains interactive.

Later removed the tracked `.env.example`; local connection settings remain in ignored `.env`, with supported fields documented in `targets/example.conf` and [configuration](docs/configuration.md).

### MIT license and documentation consistency

Added the [MIT License](LICENSE) for the project, including the original wallpaper artwork and its PNG exports. Updated the README and wallpaper asset notes to state the redistribution license.

Clarified the distinction between the regular installer and full development startup: `make dev` provisions packages, deploys user configuration, and activates greetd, supported Plymouth boot layouts and selected desktop services before starting the watcher. Regular installation and subsequent watcher events do not run this system activation. See [compatibility](docs/compatibility.md) and [system UI](docs/system-ui.md) for boundaries and recovery.
