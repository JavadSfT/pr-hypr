# PR-HYPR · Hyprland Desktop

An Arch Linux desktop framework with a dark industrial default theme, modular Hyprland Lua configuration, and managed development over SSH.

## Project status

I develop this project with AI assistance. At this stage, it is a personal project for learning and enjoyment. If you choose to use it, you are responsible for how you use it and for any changes it makes to your system.

![VOID wallpaper](themes/default/wallpaper.svg)

## Desktop

- Floating Waybar status panel with persistent workspaces, clock, system metrics, audio, network and tray.
- Original architectural wallpaper, icon-grid application launcher, notifications, terminal palette and lock screen.
- Six-card session menu and coordinated Thunar file manager styling and visual preferences.
- Shared semantic theme tokens; component-specific output is generated deterministically.
- Conservative VM profile and a separate workstation profile with subtle compositor effects.
- Explicit application shortcuts, screenshot capture and a confirmation-based power menu.

## Requirements

The development host uses Bash, Python 3, Git, OpenSSH, rsync, inotify-tools and Make. Lua 5.3+ is needed when regenerating framework Lua sources. ShellCheck and shfmt support local checks.

The target runs **Arch Linux and Hyprland 0.57.x**. Install the declared desktop packages using the [installation guide](docs/installation.md). No packages, system services, display managers or GPU settings are changed by the development watcher.

## Development

Keep connection settings in the ignored `.env`. See [configuration](docs/configuration.md) for the available fields.

```bash
make deploy   # Apply once with interactive SSH
make dev      # Auto-confirm packages, activate VOID, and watch
make display  # Inspect the guest resolution and available modes
```

The watcher authenticates once, validates the configuration, stages files, creates a backup, applies only managed paths, and activates the affected desktop components. It performs an initial reconciliation and watches subsequent changes. Missing Waybar, Mako and Hyprpaper processes are started in the selected graphical session, including when files are already current. Stop with Ctrl+C.

An active Hyprland session is required for visual activation. When there is no session, files can deploy but runtime activation is reported as skipped. Multiple sessions require an explicit INSTANCE in local settings. No SSH password is saved. `.env` and screenshots are excluded from Git.

For a fullscreen VirtualBox guest, see [display troubleshooting](docs/troubleshooting.md#virtualbox-display-size).

## Configuration

| Path | Responsibility |
|---|---|
| `config/hypr/` | Compositor modules, bindings and desktop actions |
| `config/` | Waybar, Kitty, Wofi, Mako and Hypr ecosystem settings |
| `themes/default/theme.conf` | Default VOID palette, typography and shape tokens |
| `assets/wallpapers/` | Bundled Obsidian wallpaper and asset notes |
| `profiles/` | VM and workstation overrides |
| `packages/` | Official and optional AUR manifests |

Hyprland consumes Lua directly. Framework Lua sources for Hyprpaper, Hypridle and Hyprlock generate native `.conf` files for those programs. Edit source files rather than generated output; the watcher regenerates stale output before deployment. See [Lua configuration](docs/lua-configuration.md) and [design](docs/design.md).

Preview VOID offline with `make preview`. The [system UI guide](docs/system-ui.md) explains the boot support and recovery.

## Keybindings

| Shortcut | Action |
|---|---|
| Super+Return | Kitty with Arch Fastfetch and an interactive shell |
| Super+V | Vim in Kitty |
| Super+Shift+V | VS Code with the VOID theme |
| Super+Shift+Return | Arch system overview in Kitty (Fastfetch) |
| Super+D / Super+Space | Application launcher |
| Super+F1 | Search the active keyboard shortcuts |
| Super+Shift+F1 | Save the desktop layout for the next login |
| Super+E | File manager |
| Super+Q | Close focused window |
| Super+Arrow / Super+Shift+Arrow | Focus / move the active window |
| Super+Ctrl+Arrow / Super+Alt+Arrow | Resize / nudge a floating window |
| Super+F / Super+T | Fullscreen / toggle floating |
| Super+S / Super+Shift+S | Open the VOID scratchpad / send a window to it |
| Super+1–0 | Select workspace 1–10 |
| Super+Shift+1–0 / Super+Ctrl+1–0 | Move focused window with / without following |
| Super+Tab | Return to the previous workspace on this monitor |
| Super+Page Up / Page Down | Cycle workspaces on this monitor |
| Super+O / Super+Escape | Card-based session and power menu, including Suspend and Hibernate |
| Super+L | Lock explicitly |
| Print or Super+Shift+P | Save and copy a screenshot |

See [desktop menus and file manager](docs/desktop-menus.md) for visual configuration, [keyboard controls](docs/configuration.md#keyboard-controls) for the full map, [VS Code](docs/configuration.md#vs-code) for the themed launcher, and [desktop layout recovery](docs/configuration.md#desktop-layout-after-a-reboot) for reboot and Hibernate behavior.

## Validation and recovery

```bash
make check
make test
make lint
make format-check
make help
```

Managed deployments retain preimages and a recovery journal. Read [troubleshooting](docs/troubleshooting.md) for SSH/TTY restoration, [security](docs/security.md) for ownership boundaries, and [compatibility](docs/compatibility.md) for verified versions and remaining limits. Manual remote commands use standard SSH authentication; key-based access can be configured through the installation guide.

The installer supports VM/workstation profiles, dry-run, configuration-only installation and explicitly approved package upgrades. AUR packages are optional in regular installation. Full `make dev` automatically confirms its selected packages, including AUR builds; see [installation](docs/installation.md) for confirmation and sudo behavior.

## License

This project is licensed under the [MIT License](LICENSE).
