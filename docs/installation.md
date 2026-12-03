# Arch bootstrap and production installation

Package commands require explicit approval and an interactive Pacman confirmation. The user-config transaction is confined to the normal user’s configuration directory. See [system UI](system-ui.md) for automatic guest activation and recovery. Prepare an already installed Arch machine and log in as a normal user with existing sudo access. Never use root SSH login.

```bash
# Arch, explicit full upgrade and bootstrap dependencies:
sudo pacman -Syu --needed openssh rsync python bash coreutils util-linux
sudo systemctl enable --now sshd
ip -brief address
install -d -m 700 ~/.local/state/hypr-framework
```

On Ubuntu, create a key only if needed (`ssh-keygen -t ed25519`) and install the public key for the normal target user:

```bash
ssh-copy-id -p 22 USER@ADDRESS
ssh -p 22 USER@ADDRESS true
```

Check the host fingerprint through the VM console before trusting it. Add a reviewed alias to the host's `~/.ssh/config` manually:

```sshconfig
Host arch-vm
    HostName ADDRESS
    User USER
    Port 22
    IdentityFile ~/.ssh/id_ed25519
    IdentitiesOnly yes
```

VirtualBox NAT can forward host 127.0.0.1:2222 to guest TCP 22; use HostName 127.0.0.1, Port 2222 in SSH config and SSH_PORT=2222 in the target file. Bridged networking gives the guest a LAN address; use a DHCP reservation if desired. Neither mode is assumed or configured automatically. Do not expose SSH to external networks unnecessarily.

Copy this repository to the Arch machine through your own reviewed Git/rsync workflow (no remote Git repository is created). Inside it:

```bash
./install.sh --help
./install.sh --profile vm --dry-run
# Installs dependencies with a full upgrade after interactive Pacman confirmation:
./install.sh --profile vm --approve-upgrade
# Already installed dependencies, only managed configuration:
./install.sh --profile vm --config-only
# Future physical machine:
./install.sh --profile workstation --dry-run
./install.sh --profile workstation --approve-upgrade
```

The install path uses the same backup journal, file ownership, validation and reload worker as remote deployment. Re-execution is safe. Unsupported OS and root execution are rejected for real installation; dry-run works on Ubuntu and never creates config/state. `--approve-upgrade` authorizes a full upgrade, while Pacman still asks for confirmation. No `--noconfirm`, `-Sy` only, forced conflict resolution or disabled signatures are used. Existing packages use `--needed`. The installer queries selected packages before execution; network/repository/package failures stop with nonzero status. After failure inspect Pacman's actual completed work and rerun a complete upgrade; there is no package downgrade rollback. A full system upgrade may update dependencies independently of this framework's version range, so review Pacman output and compatibility before accepting.

Optional apps/developer tools:

```bash
./install.sh --profile workstation --with-apps --approve-upgrade
./install.sh --profile workstation --with-apps --with-development --with-aur --aur-helper paru --approve-upgrade
```

Both desktop profiles include Vim and Fastfetch. Default shells in Kitty 0.50.1+ display the built-in Arch logo at startup. Zellij is included with `--with-development` and can be launched with `zellij` from Kitty. On an existing target, make sure Vim and Fastfetch are installed before using their shortcuts.

AUR apps are excluded without `--with-aur`. Only the one selected already installed helper is used, never as root. No helper is downloaded or built automatically. For a missing helper, review [the AUR procedure](https://wiki.archlinux.org/title/Arch_User_Repository) and bootstrap one yourself, for example:

```bash
sudo pacman -Syu --needed base-devel git
# As your normal user, in a review directory:
git clone https://aur.archlinux.org/paru.git
cd paru
less PKGBUILD
# Review all referenced files and URLs before building:
makepkg -si
```

Never run a downloaded install script blindly. Review PKGBUILDs on every install/update; helper behavior varies, and opt-in is not a claim that packages are trusted. AUR candidate availability could not be verified through protected pages during initialization.

The regular `./install.sh` / `make install` path does not run system UI activation or explicitly enable services, even when `--with-system-ui` installs the supporting package. Full development startup through `make dev` also configures the guest's login, supported boot splash and selected desktop services before starting the watcher. PipeWire and WirePlumber use Arch's user socket and session activation. See [compatibility](compatibility.md#regular-installation-and-full-development-startup) for the mode distinction and [system UI](system-ui.md) for network, Bluetooth and recovery behavior. Use `make dev DEV_FLAGS=--config-only` to watch user configuration without package provisioning or system activation.

From a TTY, start the configured desktop explicitly:

```bash
Hyprland --config "$HOME/.config/hypr/hyprland.lua"
```

Review old `hyprland.conf` separately; the framework refuses to install over an existing legacy entrypoint. It never silently removes it. Confirm the VM's graphics support before relying on Hyprland; keep SSH/TTY access open for first deployment.

## Install from the development host

The target needs Arch with working SSH access and sudo for the normal target user. Development startup installs Python and rsync when needed. Run `make dev` to install the profile's official packages, Chrome, Spotify and VS Code, and the VOID system UI. The command uses an existing `paru` or `yay` helper, or prepares `yay-bin` for review and installation as the normal user. Pacman and AUR review prompts use the interactive terminal.

`make dev DEV_FLAGS=--dry-run` previews the plan without an SSH connection. The [system UI guide](system-ui.md) describes supported boot layouts and recovery.
