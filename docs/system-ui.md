# VOID login and boot

VOID supplies a native console login via greetd and tuigreet, and a Plymouth splash using the native two-step plugin, packaged spinner assets, and the original VOID watermark. The greeter launches the managed Hyprland Lua entrypoint as the authenticated user. PAM and the package's standard greetd configuration stay in place.

## Provision and stage the assets

Run from the development checkout with a configured Arch target and an interactive terminal.

```bash
./dev.sh --provision --with-system-ui --approve-upgrade
```

This installs the selected Arch packages, builds and installs `pr-hypr-void-system-ui` using makepkg and Pacman, and deploys the configuration resources to `~/.config/pr-hypr/system-ui/`. The package registers the splash under `/usr/share/plymouth/themes/pr-hypr-void/` and installs login examples under `/usr/share/pr-hypr/system-ui/`. Run provisioning again to rebuild the package after system UI edits. Activate it from the Arch console with another TTY and SSH available for recovery.

## Activate the login screen

Confirm that `getent passwd greeter` succeeds and that the installed `greetd --help` offers `--config`. Check the current login service with `systemctl status display-manager.service`. If another manager is configured, make the service change deliberately on the guest before enabling greetd. Start `Hyprland --config "$HOME/.config/hypr/hyprland.lua"` successfully as the intended normal user before relying on the greeter.

Review the staged TOML and unit override. These commands create dedicated files and leave the package's `/etc/greetd/config.toml` available for recovery. Check any files already present at the two destinations before replacing them.

```bash
stage=/usr/share/pr-hypr/system-ui
sudo install -d -m 0755 /etc/systemd/system/greetd.service.d
sudo install -m 0644 "$stage/greetd.toml" /etc/greetd/pr-hypr.toml
sudo install -m 0644 "$stage/greetd.service.conf" /etc/systemd/system/greetd.service.d/80-pr-hypr.conf
sudo systemctl daemon-reload
sudo systemctl enable greetd.service
```

Check the effective service with `systemctl cat greetd.service`. Enabling it schedules startup at boot. To recover, switch to another TTY or use SSH, remove the dedicated `80-pr-hypr.conf` drop-in, and use `sudo systemctl daemon-reload`. If needed, disable greetd and restore the previous display manager you recorded. The systemd boot argument `systemd.mask=greetd.service` can temporarily skip the greeter. [greetd configuration manual](https://man.archlinux.org/man/greetd.5.en) · [tuigreet 0.11.1](https://github.com/tuigreet/tuigreet/blob/0.11.1/README.md)

## Activate the splash

Record the current theme with `plymouth-set-default-theme`. Confirm that Pacman installed the custom theme, then select it.

```bash
pacman -Q pr-hypr-void-system-ui
plymouth-set-default-theme --list
sudo plymouth-set-default-theme pr-hypr-void
```

Inspect the guest's boot manager, kernel command line, and initramfs generator before editing anything. Keep the existing boot entry available. Enable `splash` in the boot entry you intend to test. Under mkinitcpio, keep the existing hook list and add `plymouth` after `systemd` if present and before `encrypt` or `sd-encrypt` on encrypted machines. Back up the current configuration and rebuild only after verifying that the correct boot filesystem is mounted. For a standard mkinitcpio setup the rebuild command is `sudo mkinitcpio -P`. Dracut, signed images and UKIs need the existing machine-specific build process. [Arch Plymouth guide](https://wiki.archlinux.org/title/Plymouth) · [Arch mkinitcpio guide](https://wiki.archlinux.org/title/Mkinitcpio)

Check the normal boot, any disk-unlock prompt, the Escape key for detailed boot messages, and the power-off transition from the VM console. To recover, boot the original entry or temporarily remove `splash`, select the previously recorded Plymouth theme, and rebuild using the same generator. The user-config transaction only covers the staged assets. Native boot and greeter verification require a running Arch target.
