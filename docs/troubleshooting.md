# Troubleshooting and recovery

| Symptom | Checks and recovery |
|---|---|
| SSH connection refused | Check guest `systemctl status sshd`, IP, NAT rule and target SSH_PORT. Enable sshd only with the explicit bootstrap command. |
| Host key mismatch | Stop and compare fingerprints at the trusted guest console. A reinstall may change keys; only after verification, remove the specific stale entry with `ssh-keygen -R HOST` (or `[HOST]:PORT`). Never disable checking. |
| IP changed | Update HostName in the local SSH alias; prefer DHCP reservation. No tracked configuration needs the real IP. |
| VirtualBox cannot connect | NAT requires explicit port forwarding; bridged requires a reachable guest LAN address. See installation.md. Avoid assumed GPU flags. |
| Missing rsync | `make doctor` identifies host absence. On target explicitly `sudo pacman -Syu --needed rsync`; host `sudo apt install rsync`. |
| No graphical session | Deploy files safely, start Hyprland in the console, inspect `make status`, then `make reload`. Skipped reload is not graphical success. |
| Multiple compositors | Run `hyprctl -j instances` locally on target and set the exact INSTANCE in ignored target config. Do not choose the first entry blindly. |
| Desktop layout absent after reboot | Confirm a layout snapshot was saved. Use Super+Shift+F1 before the first reboot after a live deployment. Automatic recovery runs on the managed Hyprland startup with one active instance and an empty desktop. See [desktop layout recovery](configuration.md#desktop-layout-after-a-reboot). |
| Invalid Hyprland configuration | Inspect staging failure or runtime `configerrors` through `make logs`. Check version range and explicit Lua entrypoint; use rollback for an applied failure. User local.lua errors must be fixed by its owner. |
| Waybar does not reload | Signals target only processes with the selected instance/display. A bar started outside that context must be restarted manually in the correct session. Inspect `waybar --log-level debug` manually; JSON acceptance does not certify CSS/modules. |
| Black screen | Switch to a TTY with Ctrl+Alt+F3 or use SSH. Preserve diagnostics, restore a backup, inspect target version and VM 3D support. Do not change GPU settings without evidence. |
| Duplicate background services | Check whether user services and compositor autostart both own the daemon. Select one startup owner; remove duplicate user-local startup definitions. No generic kill-all is used. |
| Missing fonts | Check `fc-match monospace`. Explicitly install reviewed font package and restart affected app. No proprietary fonts are downloaded. |
| AUR failure | Stop; review PKGBUILD, helper output, dependencies and architecture. Never retry as root or bypass signatures/TLS. Official packages and managed config remain separate from AUR recovery. |
| Restricted network | Keep existing configuration; inspect SSH/DNS/proxy/mirror reachability. Missing tools must be explicitly installed from trusted sources. Never disable verification. |
| Managed drift | Preserve the local edit, reconcile into repository or restore the expected known content manually. Automatic overwrite/rollback refuses changed files to avoid losing work. |
| Interrupted deployment | Do not assume rollback. Inspect backups/logs and run rollback; applying journal prevents another apply. Orphan staging directories may remain after transfer interruption. |

## Rollback over SSH

```bash
make status TARGET=arch-vm
make logs TARGET=arch-vm
make backups TARGET=arch-vm
make rollback TARGET=arch-vm
# Or select the current recovery point printed by backups:
make rollback TARGET=arch-vm BACKUP=YYYYMMDDTHHMMSS.ffffff-012345abcdef
```

Only the current deployment head may be restored; repeat with its predecessor to go further back, subject to retention. A successful file restore can still report runtime reload failure, which must be investigated separately. The framework never reports success after SSH disconnect. Backup corruption or edited managed files blocks automated recovery; manually preserve those files before attempting any repair.

## TTY recovery without SSH

Log in as the same normal target user, enter a local copy of this repository, and invoke the same confined worker:

```bash
printf '%s
' '{"action":"backups"}' | python3 -B scripts/deploy/target_agent.py
printf '%s
' '{"action":"rollback","backup":"latest"}' | python3 -B scripts/deploy/target_agent.py
```

No compositor is needed to restore files. If the local copy is unavailable, inspect `~/.local/state/hypr-framework/backups/<ID>/metadata.json` and preimages under files/ from the TTY. Preserve the journal and changed files; copy only reviewed exact paths, remove only entries explicitly marked newly created, and never replace the whole ~/.config directory. A broken GUI can also be started temporarily with an independently reviewed recovery config using `Hyprland --config /absolute/path/recovery.lua`. Do not delete the only backup or reboot automatically.

## Watcher login and rsync prerequisites

Run `./dev.sh` in a terminal and enter the normal Arch user's SSH password when requested. The password is requested only when opening the temporary shared connection. With SSH keys already configured it may not be requested. If an unknown host key is rejected, verify its fingerprint through the target console and establish trust manually with normal SSH; never turn off host-key checks. If authentication fails, verify SSH_USER/SSH_HOST in the ignored target config and test normal SSH first. A missing remote rsync must be installed explicitly on Arch with `sudo pacman -Syu --needed rsync`; no installation happens in response to a file change. Hyprland must use the managed Lua entrypoint for its reload to apply these files.

## VirtualBox display size

In the VirtualBox **View** menu, enable **Auto-resize Guest Display** and select **Full-screen Mode**. The default shortcuts are `Host+G` and `Host+F`. The host window and the guest resolution are independent. If the window fills the host screen but the desktop is still smaller, run `make display` to inspect the active guest resolution and its available modes.

VMSVGA automatic resizing relies on VirtualBox Guest Additions and guest display integration. On the guest console, check `pacman -Q virtualbox-guest-utils`, `systemctl status vboxservice` and `command -v VBoxDRMClient`. For a known fullscreen size, set `VM_DISPLAY_MODE` to a matching mode from `make display` in the ignored `.env` or named target file. Run `make deploy`, then `make display` to verify the result. Restart any existing `make dev` process after changing this setting. Clear the setting to use the preferred mode again. [Oracle Guest Additions guide](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/guestadditions.html), [Oracle fullscreen and auto-resize shortcuts](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/AdvancedTopics.html).
