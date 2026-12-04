# Configuration

Hyprland uses native Lua modules. Edit the new framework sources `config/hyprpaper/hyprpaper.lua`, `config/hypridle/hypridle.lua` and `config/hyprlock/hyprlock.lua`, then run `make generate` to update their native `.conf` outputs. See [Lua configuration](lua-configuration.md).

## Local environment file

Connection values belong in the repository-root `.env` (ignored by Git). Create the file directly if needed. Set `TARGET_NAME` and `SSH_HOST`, and set `SSH_USER` and `SSH_PORT` when needed. `targets/example.conf` shows the supported syntax.

`./dev.sh` and remote CLI commands read `.env` when no target is explicitly selected. TARGET/HYPR_TARGET or --target selects `targets/<name>.conf` if present; otherwise `.env` may supply that target only if TARGET_NAME matches. Multiple targets remain supported. Git ignores `.env` and `.env.*`. `.env` is parsed as literal data by the existing validator; it is never shell-sourced. Do not add password fields, export statements, shell quotes or command substitutions. Keep permissions at 0600.

`targets/<name>.conf` files are ignored except `example.conf`. Names contain letters, digits, underscores or hyphens; TARGET_NAME must match the filename. Each non-comment line is exactly KEY=value, without shell quotes, interpolation, inline comments or whitespace padding. Unknown/duplicate keys and shell metacharacters fail. Never source target files. Multiple files represent multiple targets.

| Key | Meaning |
|---|---|
| TARGET_NAME | Required local identifier |
| SSH_HOST | Required SSH alias, hostname or unbracketed IPv6 address |
| SSH_PORT | 1–65535; defaults to 22; explicitly overrides SSH alias Port |
| SSH_USER | Optional username; empty uses SSH config; root rejected remotely too |
| SSH_IDENTITY | Optional absolute private-key path reference, never key contents |
| PROFILE | vm or workstation |
| VM_DISPLAY_MODE | Optional VM mode in `WIDTHxHEIGHT` or `WIDTHxHEIGHT@HZ` format. Use a mode listed by `make display`. |
| STAGING_DIR | State-relative staging or staging/child; not arbitrary remote directories |
| INSTANCE | Optional exact signature from hyprctl instances |
| RETAIN_BACKUPS | Successful recovery points to retain, 1–1000; minimum one |

Use standard OpenSSH aliases for advanced settings; private credentials and machine settings belong outside Git. Host-key verification is always strict. Set SSH_PORT to match any alias-specific port. `make deploy`, `make dev` and `make display` let OpenSSH prompt for authentication. Passwords are never stored.

Managed destinations are individual files beneath `~/.config`: hypr, waybar, kitty, wofi, mako, hyprpaper, gtk-3.0, fastfetch and environment.d. Hyprlock/hypridle configs go under hypr as expected by their defaults. Nonstandard XDG_CONFIG_HOME is unsupported: move to standard paths or extend the confinement model deliberately. A source tree symlink is rejected. Custom local compositor settings belong in `~/.config/hypr/local.lua`, loaded last and never owned by the manifest. Monitors use automatic detection by default. `VM_DISPLAY_MODE` writes the selected mode into the managed VM profile for that target. Clear the setting to return to the preferred mode and restart any running watcher after changing the value. Editing managed target files introduces drift and blocks later writes until reconciled with source or restored manually.

Both profiles use VOID and its wallpaper. The VM profile uses short window-entry and opacity transitions with blur and shadows disabled. The workstation profile adds spring-based window entry, eased geometry changes, workspace slides and scratchpad transitions. See [motion presets](design.md#kitty-and-motion) for motion and terminal-close confirmation behavior.

## Keyboard controls

`Super+F1` opens a searchable list of the current session's described keyboard bindings. Type part of a shortcut or its action, and close the list with `Escape`. Add a `description` when defining bindings in `local.lua` to show them there. Waybar presents status and tray icons. Hyprland keeps focus under keyboard control while the pointer moves, hides the cursor on keypress and avoids cursor warping.

| Shortcut | Action |
|---|---|
| Super+Return / Super+V / Super+Shift+Return | Open Kitty / Vim / Fastfetch |
| Super+Shift+V | Open VS Code with the VOID theme |
| Super+Shift+F1 | Save the desktop layout immediately |
| Super+D or Super+Space / Super+R / Super+E | Open application launcher / command launcher / file manager |
| Super+Arrow / Super+Shift+Arrow | Focus or move a window in that direction |
| Alt+Tab / Alt+Shift+Tab | Cycle forward or backward through windows |
| Super+Ctrl+Arrow | Resize in 24-pixel steps. Hold to repeat. |
| Super+Alt+Arrow / Super+C | Nudge or center a floating window |
| Super+T / Super+J / Super+Q | Toggle floating / change Dwindle split / close window |
| Super+F / Super+Shift+F | Toggle fullscreen / maximize |
| Super+F2 / Super+F3 / Super+F4 | Open audio / network / Bluetooth settings |
| Super+F5 / Super+F6 | Restore the last notification / dismiss a notification |
| Super+Minus / Super+Equal / Super+M | Lower volume / raise volume / mute audio |
| Super+Shift+M | Toggle microphone mute |
| Print or Super+Shift+P | Save and copy a screenshot |
| Super+L | Lock the session |
| Super+O / Super+Escape | Open the card-based session menu |

Dedicated media, volume and brightness keys use the packaged desktop utilities. Applications provide their own keyboard shortcuts. Automatic idle locking remains opt-in.

## VS Code

After deploying the configuration, press `Super+Shift+V` to open the VOID editor. The launcher uses the first installed command among `code`, `code-oss` and `codium`. If none is on PATH, Hyprland shows a notification. Microsoft VS Code is already available through the optional AUR development package list.

The launcher uses separate user data and extensions under `~/.config/pr-hypr/vscode`. Open the editor through its usual application launcher for your existing settings and extensions. The framework owns only `launch.sh` and `User/settings.json` in the themed instance. Make persistent changes to the shared editor settings in `config/vscode/User/settings.json.in`, run `make theme`, then deploy. Workspace settings can still override the themed defaults. Add any extensions you need from inside the VOID instance.

Use the same launcher from a terminal to open a project with its VOID settings:

```bash
bash ~/.config/pr-hypr/vscode/launch.sh .
```

Save work and reopen the themed instance to pick up startup settings after a deployment. Portable builds can override the isolated directory arguments. The themed launcher is designed for native Arch packages. [VS Code command line](https://code.visualstudio.com/docs/configure/command-line#_isolating-vs-code-instances)

## Workspaces

Hyprland keeps workspaces 1–5 alive when empty. Workspaces 6–10 are created on demand. Output assignment uses Hyprland's normal monitor selection. Waybar shows workspace state.

| Shortcut | Action |
|---|---|
| Super+1–0 | Focus workspace 1–10, with 0 for 10 |
| Super+Shift+1–0 | Move the focused window and follow it |
| Super+Ctrl+1–0 | Move the focused window and stay on the current workspace |
| Super+Tab | Return to the previous workspace on the current monitor |
| Super+Page Up / Super+Page Down | Cycle through existing workspaces on the current monitor |
| Super+Alt+Page Up / Page Down | Focus the previous or next monitor |
| Super+Alt+Shift+Page Up / Page Down | Move the focused window to the previous or next monitor |
| Super+S / Super+Shift+S | Toggle the VOID scratchpad / send the focused window to it |

Workspace rules and bindings are in `config/hypr/modules/workspaces.lua`. See [Lua configuration](lua-configuration.md) for the complete load order.

## Desktop layout after a reboot

Hyprland saves the active numbered workspace and the arrangement of up to 32 tiled Kitty windows on workspaces 1–10. At the next login to the managed desktop, it reopens fresh terminals, restores the Dwindle split directions and approximate proportions, and returns to the saved workspace. Kitty starts in a saved child directory when available and uses the home directory as a fallback. The layout uses the current display assignment.

Automatic saving starts with Hyprland and writes a snapshot after the layout stabilizes. Use `Super+Shift+F1` to save immediately, including before the first reboot after deploying into an already-running session. The session menu also saves immediately after confirming Log out, Reboot, or Power off. Automatic saving pauses when logind reports shutdown. The layout file lives at `$XDG_STATE_HOME/hypr-framework/desktop-layout.json`, with `~/.local/state` as the standard state base.

Terminal tabs, scrollback, running commands, floating windows, scratchpads and other applications require their own application recovery or a full system resume. A successful Hibernate resumes the original processes and compositor state. A normal `sudo reboot` ends them. [systemd sleep](https://www.freedesktop.org/software/systemd/man/latest/systemd-suspend.service.html)

## Hibernate on Arch

Open the session menu with `Super+O` or `Super+Escape`. Choose **Hibernate** and confirm. The menu asks logind whether hibernation is available to the current session, then requests `systemctl hibernate`. A successful hibernate writes the system's memory image to disk and powers down. The next boot can resume the same applications, windows and workspaces.

Arch needs sufficient active disk-backed swap and a working early-boot resume path. RAM-backed zram alone cannot retain the image after power-off. The correct resume setup depends on the kernel, swap device, filesystem, encryption and initramfs. Inspect support from a local Arch session with these read-only commands:

```bash
cat /sys/power/state
swapon --show=TYPE,SIZE,USED
busctl --system call org.freedesktop.login1 /org/freedesktop/login1 \
    org.freedesktop.login1.Manager CanHibernate
```

`disk` in the kernel state list indicates kernel support. Logind's `yes` permits a request and `challenge` requires authorization. A permitted request does not verify that the next boot can find and restore the image.

On UEFI installations with a compatible systemd initramfs, systemd can pass the swap location to early boot in the `HibernateLocation` EFI variable. An explicit configuration uses `resume=` for the device and, for swapfiles, `resume_offset=` for the file's physical offset. Btrfs swapfiles require Btrfs-specific creation and offset calculation. If swap is encrypted, early boot needs access to a key that can decrypt the saved image. Use the Arch instructions for the installed initramfs and bootloader. Normal project sync deploys the menu and Lua configuration under `~/.config`. Swap and boot setup are host administration tasks. [Arch hibernation guide](https://wiki.archlinux.org/title/Power_management/Suspend_and_hibernate#Hibernation) · [systemd resume generator](https://www.freedesktop.org/software/systemd/man/latest/systemd-hibernate-resume-generator.html) · [Btrfs swapfile guide](https://btrfs.readthedocs.io/en/latest/Swapfile.html#hibernation).

After setting up resume, save work and try Hibernate from the local Arch desktop. Power the machine back on into the same Arch installation and verify that an open window on a secondary workspace is restored. For a failed request or resume, inspect `journalctl -b -u systemd-hibernate.service -u systemd-hibernate-resume.service`. After a fresh boot, use `-b -1` to inspect the request from the previous boot if the journal is persistent. [Kernel hibernation documentation](https://docs.kernel.org/power/swsusp.html).

## Sessions

The worker derives `/run/user/<actual UID>`, enumerates `hyprctl -j instances`, rejects stale/missing IPC sockets, checks Wayland socket ownership and selects exactly one compositor. Explicit INSTANCE resolves ambiguity. It constructs the standard user bus address only if that user's bus exists; it does not import arbitrary systemd environment variables or inherit another session's signature. Processes are matched by UID, exact comm, compositor signature and Wayland display before signals. Ambiguous/no sessions permit safe file application and report runtime skips. These discovery rules require Linux /proc and standard systemd runtime layout. Nonstandard buses or sandboxed processes may need manual reload.

Waybar's native `config` entrypoint includes the managed strict-JSON `config.json`. Keep normal bar options in config.json; the small entrypoint is needed for Waybar's default filename discovery.
