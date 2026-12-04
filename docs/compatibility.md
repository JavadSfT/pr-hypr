# Compatibility record

Documentation inspected 2026-12-02. Initial entries below were documentation/package observations; the later authorized live watcher verification is recorded separately below. Supported deployment range is deliberately **Hyprland 0.57.x, Lua**; older Hyprlang configurations and future minors are rejected until reviewed. The host can run diagnostics and installation plans without Hyprland. Source parsing requires Python >=3.10 (Ubuntu 24.04 includes 3.12); the Arch target needs Python and `luac` from `lua`.

| Component | Observed version / format | Validation and runtime policy |
|---|---|---|
| Hyprland | Arch 0.57.2; upstream v0.57.0 Lua example | `luac -p`, feature-probed `--verify-config`; `hyprctl reload` then JSON `configerrors` |
| Waybar | Arch 0.16.0; strict JSON subset of JSONC, GTK CSS | JSON parse, UTF-8/NUL and brace checks; selected-session SIGUSR2; visual acceptance unverified |
| Kitty | Arch 0.51.1; kitty.conf | structural; selected-session SIGUSR1; new windows for settings requiring restart |
| Wofi | Arch 1.5.3; key=value / GTK CSS | structural; next launch |
| Mako | Arch 1.11.0; key=value | structural; `makoctl reload`, IPC health check |
| Hyprpaper | Arch 0.8.5; hyprpaper.conf | framework Lua → native Hyprlang .conf; selected-session wallpaper backend restart |
| Hyprlock | Arch 0.9.7; Hyprlang component config | framework Lua → native Hyprlang .conf; structural checks; manual launch only |
| Hypridle | Arch 0.1.8; Hyprlang component config | framework Lua → native Hyprlang .conf; inert without listeners; reviewed manual startup/restart |
| VS Code | Native Linux CLI and strict JSON user settings | JSON and Bash syntax checks; themed session opened manually via Super+Shift+V |

Hyprland's Lua transition does not imply other hypr* components accept Lua natively. This framework now supplies Lua source functions for Hyprpaper, Hypridle and Hyprlock and generates their native `.conf` files with `make generate`; see [lua-configuration.md](lua-configuration.md). Current upstream component parser headers were rechecked on 2026-12-02 and still declare Hyprlang parsers. Sources use explicit `dofile` modules and a start event to avoid daemon duplication on reload. Start with `Hyprland --config ~/.config/hypr/hyprland.lua`; existing `hyprland.conf` requires deliberate manual migration. Running compositors must also have been launched with this Lua entrypoint. The framework cannot prove which custom entrypoint an already running session uses; verify it before live deployment. Staged verification redirects imports to the staged tree and excludes user-local overrides. Staged checking uses its own private XDG runtime directory so it also works outside a graphical login. Runtime checks include the user's `hypr/local.lua`, so errors there can trigger rollback without being repairable by managed configuration. The v0.57.0 CLI can emit a lone closing bracket for an empty JSON instance list; discovery handles that exact upstream case as no instances and rejects other malformed JSON. No running compositor means runtime checks/reload are explicitly skipped. Ambiguous instances allow deployment but skip reload until INSTANCE is selected.

Official manifest entries and their source links are enumerated in [package-sources.md](package-sources.md).

Only strict JSON files are currently accepted for Waybar; adding .jsonc fails explicitly until a JSONC-aware validator is implemented. JSON is a valid subset of JSONC; no `.jsonc` file is shipped and a JSONC parser is not claimed. Other components have no integrated standalone semantic checker here. Structural validation cannot certify their options. Lua syntax may be skipped on the Ubuntu host if luac is absent but is mandatory on the target.

The translucent Obsidian update uses Kitty's native background opacity, RGBA notification colors in Mako, and Hyprland 0.57.0 window opacity and layer blur rules. These options were checked against the upstream references. The generated Waybar and Wofi styles also passed a local GTK 3 parser check. Appearance and keyboard shortcuts still require verification in a running Arch session. [Kitty configuration](https://sw.kovidgoyal.net/kitty/conf/#opt-kitty.background_opacity), [Mako colors](https://man.archlinux.org/man/mako.5.en#COLORS), [Hyprland window rules](https://wiki.hypr.land/0.57.0/configuring/core/rules/window-rules/), [Hyprland layer rules](https://wiki.hypr.land/0.57.0/configuring/core/rules/layer-rules/).

On 2026-12-04 the VS Code CLI directory flags, native theme settings, and Hyprland 0.57.0 opacity overrides and blur brightness were checked against upstream documentation. The managed editor uses built-in theming and has no extension requirement. Live appearance, window class matching and launch behavior still need verification on a running target. [VS Code CLI](https://code.visualstudio.com/docs/configure/command-line), [VS Code theme colors](https://code.visualstudio.com/api/references/theme-color), [Hyprland window rules](https://wiki.hypr.land/0.57.0/configuring/core/rules/window-rules/), [Hyprland blur](https://wiki.hypr.land/0.57.0/configuring/core/config-options/#blur).

Required package groups: `packages/pacman/core.txt` and `desktop.txt`; optional developer group `development.txt`, applications `optional.txt`. Every intended official package is checked with `pacman -Si` before explicit installation. No VM-only packages enter workstation installation. AUR candidates are Google Chrome (`google-chrome`), Microsoft VS Code (`visual-studio-code-bin`), Spotify (`spotify`); their authoritative pages blocked automated access, so current availability is **unverified** and helper prompts/PKGBUILDs must be reviewed. Telegram (`telegram-desktop`) was verified in the official Extra repository and is checked again by the installer. No helper is bootstrapped automatically.

## Official sources

On 2026-12-04 the Kitty 0.51.1 `count-background` parser and native negative
close-confirmation semantics were checked against the official configuration
documentation and tagged source. The Hyprland v0.57.0 example confirms native
spring curves and separate opacity/geometry animations. Wofi v1.5.3's tagged
`src/wofi.c` confirms percentage dimensions are initially parsed as pixels and
corrected by a timer after mapping; the launcher now supplies final dimensions
from the focused output before launching Wofi. Local tests exercise normal,
scaled, rotated, small and invalid monitor responses with substituted IPC.
GTK 3 stylesheets are parsed separately from local structural checks. Actual
frame pacing, Kitty prompt detection, native Wofi population time and appearance
still need verification in an authorized target session.
[Kitty close confirmation](https://sw.kovidgoyal.net/kitty/conf/#opt-kitty.confirm_os_window_close),
[Kitty 0.51.1 parser](https://github.com/kovidgoyal/kitty/blob/v0.51.1/kitty/options/utils.py),
[Hyprland 0.57.0 example](https://github.com/hyprwm/Hyprland/blob/v0.57.0/example/hyprland.lua),
[Wofi 1.5.3 source](https://hg.sr.ht/~scoopta/wofi/tree/v1.5.3/item/src/wofi.c).

The desktop layout recorder uses the Hyprland 0.57.0 JSON client fields and Dwindle layout messages, the logind shutdown property, and Kitty's directory argument. These interfaces were checked upstream on 2026-12-04. Isolated tests exercise snapshot and restore behavior with mocked IPC. Native reboot and hibernate resume still need testing on the target. [Hyprland IPC source](https://github.com/hyprwm/Hyprland/blob/v0.57.0/src/ipc/s1/Commands.cpp) · [Dwindle](https://wiki.hypr.land/0.57.0/configuring/layouts/dwindle-layout/) · [logind](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html) · [Kitty CLI](https://sw.kovidgoyal.net/kitty/invocation/)

- [Hyprland v0.57.0 example and API usage](https://github.com/hyprwm/Hyprland/blob/v0.57.0/example/hyprland.lua)
- [Hyprland CLI source and verify-config](https://github.com/hyprwm/Hyprland/blob/v0.57.0/src/main.cpp)
- [Lua introduction](https://hypr.land/news/26_lua/), [hyprctl](https://wiki.hypr.land/configuring/core/advanced-configuration/using-hyprctl/)
- [Arch Hyprland](https://archlinux.org/packages/extra/x86_64/hyprland/), [Waybar](https://archlinux.org/packages/extra/x86_64/waybar/), [Kitty](https://archlinux.org/packages/extra/x86_64/kitty/), [Wofi](https://archlinux.org/packages/extra/x86_64/wofi/), [Mako](https://archlinux.org/packages/extra/x86_64/mako/)
- [Arch Hyprpaper](https://archlinux.org/packages/extra/x86_64/hyprpaper/), [Hyprlock](https://archlinux.org/packages/extra/x86_64/hyprlock/), [Hypridle](https://archlinux.org/packages/extra/x86_64/hypridle/)
- [Waybar signal reload](https://github.com/Alexays/Waybar/wiki/Configuration), [Kitty reload](https://sw.kovidgoyal.net/kitty/conf/), [Mako control](https://github.com/emersion/mako/blob/master/doc/makoctl.1.scd)
- [Arch package database](https://archlinux.org/packages/), [AUR Chrome](https://aur.archlinux.org/packages/google-chrome), [VS Code](https://aur.archlinux.org/packages/visual-studio-code-bin), [Spotify](https://aur.archlinux.org/packages/spotify)

Package availability and component schemas change on Arch; inspect actual target `make status` and current authoritative documentation before updating the supported range.

## Regular installation and full development startup

The regular `./install.sh` / `make install` path installs selected packages and deploys managed user configuration. It does not run system UI activation or explicitly enable system services; selecting `--with-system-ui` installs the system UI package without activating it. The SSH bootstrap commands in the [installation guide](installation.md) are manual prerequisites.

`make dev` / `./dev.sh` selects full development startup. It provisions the profile's official, application, development and AUR packages plus the VOID system UI package, synchronizes user configuration, then invokes the root-owned activation program through sudo before starting the watcher. Package confirmations and AUR build/review prompts are automatically accepted or skipped during full development startup, as explicitly selected by that mode. Package installation and system activation share one SSH TTY and a temporary sudo ticket; managed configuration sync remains a normal user transaction between them. This activation configures greetd for the next boot, selects `graphical.target` when needed, reloads systemd, and enables Bluetooth when its unit is disabled; it starts Bluetooth only when a controller is present. NetworkManager is enabled for the next boot only when its unit is disabled and no competing network service is active or enabled. The current network connection and graphical session are preserved. PipeWire and WirePlumber rely on Arch's user socket and session activation.

Plymouth activation supports recognized mkinitcpio layouts with GRUB or systemd-boot, including compatible unsigned UKIs. Unsupported or protected boot layouts leave the splash unchanged; see [system UI](system-ui.md) for exact limitations and the separate system recovery journal. Host checks and mocked tests do not establish native login or boot acceptance.

`make dev DEV_FLAGS=--config-only` skips package provisioning and system activation. Regular sync/deploy and subsequent watcher events only reconcile managed user configuration; they do not install packages or rerun system activation. Neither installation mode automatically configures GPU drivers, VirtualBox guest services or hardware power behavior.

## Component parser sources checked for Lua generation

- [Hyprpaper parser](https://github.com/hyprwm/hyprpaper/blob/main/src/config/ConfigManager.hpp)
- [Hypridle parser](https://github.com/hyprwm/hypridle/blob/main/src/config/ConfigManager.hpp)
- [Hyprlock parser](https://github.com/hyprwm/hyprlock/blob/main/src/config/ConfigManager.hpp)

Framework Lua generation does not change these programs' native language support. Generation requires a Lua 5.3+ interpreter on the development host; deploying checked-in generated artifacts does not. The Arch target already includes `lua` for mandatory compositor syntax checks.

## Workspace and Hibernate controls

The workspace module uses Hyprland's Lua workspace rules, selectors and window move dispatcher. The session menu queries logind's `CanHibernate` before invoking `systemctl hibernate`. The workspace bindings and menu flow were checked locally with substituted compositor and system commands. Native Hyprland acceptance and an Arch power-off/resume cycle remain unverified. [Hyprland 0.57.0 example](https://github.com/hyprwm/Hyprland/blob/v0.57.0/example/hyprland.lua) · [0.57.0 dispatchers](https://wiki.hypr.land/0.57.0/configuring/core/dispatchers/) · [Workspace rules](https://wiki.hypr.land/configuring/core/rules/workspace-rules/) · [Workspace selectors](https://wiki.hypr.land/configuring/selectors/) · [logind D-Bus API](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html).

The keyboard controls were checked against the pinned Lua dispatcher implementation and the 0.57.0 `hyprctl binds` JSON fields. Waybar 0.16.0 implements the status panel's `passthrough` option in its bar source. Local tests cover keyboard binding registration, shortcut search with simulated IPC, and motion profile selection. Physical key delivery and frame timing require a running Arch session. [Hyprland dispatchers](https://github.com/hyprwm/Hyprland/blob/v0.57.0/src/config/lua/bindings/LuaBindingsDispatchers.cpp) · [Hyprland IPC](https://github.com/hyprwm/Hyprland/blob/v0.57.0/src/ipc/s1/Commands.cpp) · [Waybar input region](https://github.com/Alexays/Waybar/blob/0.16.0/src/bar.cpp).

## Live watcher verification — 2026-12-02

An explicitly configured Arch VM was reached as a normal user and reported Hyprland 0.57.2. After owner approval, `sudo pacman -Syu --needed rsync` installed rsync and upgraded the selected system packages (Firefox and mbedtls3). The root dev.sh entrypoint authenticated once through a temporary OpenSSH master. Real rsync transfer, target luac checks, Hyprland --verify-config, managed backups, recovery, incremental watched changes and Hyprland reload were exercised successfully. A harmless Lua comment was added and restored; both revisions were observed on target and accepted without compositor configuration errors. The test watcher/master was stopped afterward.

The first live run exposed an upstream empty-error representation `[""]`: the framework now ignores blank error strings while still rejecting nonempty errors and malformed response types. The initial false rejection caused file restoration; recovery and the subsequent deployment completed successfully. Regression coverage was added. This verifies the actual 0.57.2 target, not every supported patch or a physical workstation. No screenshot or complete visual acceptance test was performed; other component signal delivery remains distinct from visual acceptance.

Waybar 0.16.0's official source searches `config` and `config.jsonc`, not config.json. The managed `config/waybar/config` entrypoint now includes `~/.config/waybar/config.json` so the existing strict JSON remains the source of settings without duplication. Both files are structurally validated. [Official filename/include implementation](https://github.com/Alexays/Waybar/blob/0.16.0/src/config.cpp).

## Live VM display and theme verification — 2026-12-02

VirtualBox was already fullscreen with VMSVGA, while the guest remained at 1280×800. The guest offered 1920×1080 at 60 Hz and had no `vboxservice` unit. Its local target settings selected that mode through the managed profile. On Hyprland 0.57.2, staged verification passed, runtime configuration errors were empty, and the active guest output reported 1920×1080 at scale 1. The updated theme and wallpaper were checksum-verified on the target. Waybar was running and the transaction recorded a successful swaybg restart. Visual appearance was not inspected by screenshot.

## VOID theme update

Wofi's search prompt and Hyprlock's label and input colors follow their native documentation. Waybar's disk module reads the filesystem rooted at `/`. The managed Fastfetch preset uses the existing official Arch package and a separate explicit JSON configuration path. Theme switching and restoration are exercised with temporary homes and mocked SSH and compositor tools. This update still requires native verification of the lock screen, Fastfetch, and wallpaper in a running Arch session.

[Wofi manual](https://man.archlinux.org/man/extra/wofi/wofi.1.en), [Hyprlock documentation](https://wiki.hypr.land/hypr-ecosystem/user/hyprlock/), [Waybar disk module](https://man.archlinux.org/man/extra/waybar/waybar-disk.5.en), [Fastfetch JSON schema](https://github.com/fastfetch-cli/fastfetch/wiki/Json-Schema), [Arch Fastfetch package](https://archlinux.org/packages/extra/x86_64/fastfetch/).

## Single VOID desktop and system UI

The animation declarations and additional bindings use the upstream Hyprland 0.57.0 Lua example and dispatcher reference. Kitty's launch wrapper uses the default-shell indicator documented for the wrapper API, which first appeared in 0.50.1. The managed Fastfetch preset requests its built-in Arch logo. The login descriptor targets tuigreet 0.11.1. The Plymouth descriptor keeps the native two-step dialog and reuses the Arch package's spinner assets. Host structural checks and package staging do not establish native login, compositor or initramfs behavior. [Hyprland 0.57.0 example](https://github.com/hyprwm/Hyprland/blob/v0.57.0/example/hyprland.lua) · [Dispatchers](https://wiki.hypr.land/0.57.0/configuring/core/dispatchers/) · [Kitty wrapper](https://sw.kovidgoyal.net/kitty/launch.html#wrapping-the-programs-run-in-new-windows) · [Fastfetch logo configuration](https://github.com/fastfetch-cli/fastfetch/wiki/Configuration) · [tuigreet 0.11.1](https://github.com/tuigreet/tuigreet/blob/0.11.1/README.md) · [Arch Plymouth files](https://archlinux.org/packages/extra/x86_64/plymouth/files/).

System login activation requires Python 3.11+ on Arch. Greetd and tuigreet compatibility is capability-based, without release-number whitelists: installed flags, a known-valid parser baseline, a malformed negative control, the candidate configuration and actual greeter argument parsing are checked before active login files change. An unavailable or unrecognized safe parser boundary is rejected. Applied login changes require next-boot health verification; see [login deployment and offline recovery](greetd-deployment.md). This does not claim that every past or future upstream interface, authentication flow or VM reboot has been tested.
