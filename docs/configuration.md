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

Managed destinations are individual files beneath `~/.config`: hypr, waybar, kitty, wofi, mako, hyprpaper and environment.d. Hyprlock/hypridle configs go under hypr as expected by their defaults. Nonstandard XDG_CONFIG_HOME is unsupported: move to standard paths or extend the confinement model deliberately. A source tree symlink is rejected. Custom local compositor settings belong in `~/.config/hypr/local.lua`, loaded last and never owned by the manifest. Monitors use automatic detection by default. `VM_DISPLAY_MODE` writes the selected mode into the managed VM profile for that target. Clear the setting to return to the preferred mode and restart any running watcher after changing the value. Editing managed target files introduces drift and blocks later writes until reconciled with source or restored manually.

Both profiles share the baseline. The VM profile disables animation and blur. The workstation profile enables compositor animation and blur. Shortcuts: Super+Return terminal, Super+D launcher, Super+E files, Super+Q close, Super+1–9 workspaces, Super+Shift+1–9 move window. Volume/brightness/media bindings call standard packaged utilities. `hypridle` is inert and not started; locking is a deliberate `hyprlock` command. Both profiles use the bundled gunmetal wallpaper. Network/Bluetooth integration tools are packaged, but service enablement is an explicit separate owner choice.

## Sessions

The worker derives `/run/user/<actual UID>`, enumerates `hyprctl -j instances`, rejects stale/missing IPC sockets, checks Wayland socket ownership and selects exactly one compositor. Explicit INSTANCE resolves ambiguity. It constructs the standard user bus address only if that user's bus exists; it does not import arbitrary systemd environment variables or inherit another session's signature. Processes are matched by UID, exact comm, compositor signature and Wayland display before signals. Ambiguous/no sessions permit safe file application and report runtime skips. These discovery rules require Linux /proc and standard systemd runtime layout. Nonstandard buses or sandboxed processes may need manual reload.

Waybar's native `config` entrypoint includes the managed strict-JSON `config.json`. Keep normal bar options in config.json; the small entrypoint is needed for Waybar's default filename discovery.
