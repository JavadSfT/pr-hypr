# Changelog

## Unreleased — Phase 01

Fixed post-build archive validation: makepkg can list an optional debug archive without producing it. Installation now requires the requested primary package, includes debug archives only when generated, resolves relative list entries from the build directory, and retains rejection of missing primary packages, symlinks and unrelated archives. Added regression coverage for these cases.

### Greetd compatibility and login recovery

Replaced the TOML multiline greeter command with dedicated greeter and authenticated-user session launchers. Preserved VOID colors, greeting customization and the explicit Hyprland Lua path, with literal shell argument serialization. Added installed-parser validation, executable/permission and unit checks, durable ownership/checksum preimages, a bounded next-boot health/rollback timer, offline emergency/vendor recovery modes, and isolated login regression tests. Login file application now explicitly reports startup as unverified until the boot check. See [deployment and TTY recovery](docs/greetd-deployment.md); live Arch/VirtualBox reboot tests remain pending.

Removed greetd/tuigreet release-number whitelists in favor of installed capability checks and positive/negative parser controls. Full development startup now automatically confirms package installation and keeps provisioning, managed sync and fixed system activation within one SSH TTY authentication scope. Added local `--yes` mode, temporary sudo refresh/revocation, unprivileged artifact builds with explicit noninteractive Pacman installation, and failure-path tests.

Corrected tuigreet preflight to accept upstream multiline version banners with build-target suffixes and read help from stderr as well as stdout. Capability-based checks now supersede version-banner validation; required option checks remain enforced.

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
