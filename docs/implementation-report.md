# Phase 01 implementation report

Initial foundation completed locally on 2026-12-02, followed by the authorized live watcher verification described below. Initial mock-only verification notes below remain historical; the follow-up records what was subsequently executed.

## Single VOID desktop and package provisioning

The checkout now ships one dark VOID palette and deploys a single wallpaper. Default Kitty shells run the built-in Arch Fastfetch logo and one configurable phrase before the shell starts. Hyprland uses documented 0.57 Lua animations and window navigation bindings. The VM uses short fades with blur and shadows disabled.

The explicit `dev --provision` phase runs once before the normal synchronization loop. Its package plan uses the configured target profile, and the optional package groups include Google Chrome, Spotify and VS Code through the selected existing AUR helper. With `--with-system-ui`, the target builds and installs `pr-hypr-void-system-ui` as a normal user through makepkg and Pacman. It carries a native Plymouth theme and dedicated greetd/tuigreet examples. The package installs files under `/usr/share`; the target's active boot configuration and login service are activated using the guest-specific procedure.

Local verification covered the full dry-run plan, a pseudo-terminal startup test for the Kitty wrapper, package staging with native spinner and password-dialog assets, and mocked SSH failure before synchronization. The configured VM returned SSH authentication failure during the read-only plan. Live package installation, native visuals and boot/login activation remain pending. [Provisioning](installation.md) · [System UI activation and recovery](system-ui.md) · [Preview](design.md).

## First VOID desktop update (historical)

This update adds the default VOID theme, preserves the Obsidian palette, and uses the existing per-file deployment and rollback journal to switch both colors and wallpaper. The checkout CLI in `bin/pr-hypr` discovers, inspects, validates, builds, selects and previews themes. The shared catalog contains 176 English phrases in 22 categories. Native desktop consumers include Wofi, Hyprlock and the opt-in terminal greeting. Fastfetch uses a dedicated managed preset, Waybar adds root filesystem usage, and the existing VM/workstation profiles select conservative and balanced motion respectively. The original VOID asset is an editable SVG with a 3840 × 2160 PNG export. No new runtime package is needed.

Local `make check test lint format-check` passed, including 64 isolated tests. Both theme validations and installation plans passed. Chromium loaded the offline preview and populated its theme controls. An interactive Bash pseudo-terminal confirmed the optional greeting prints once and skips disabled, SSH and noninteractive cases. The new CI workflow is defined in the checkout and awaits execution on GitHub.

The actual VM returned an SSH authentication failure during the read-only plan. The new theme, native compositor behavior and hardware-dependent appearance remain pending live verification. Earlier live verification below applies to the earlier configuration. Boot and display-manager integration, sound, hardware-specific status indicators and automatic idle policy remain roadmap work.

After configuring a working SSH identity or agent, these commands review and apply the update to an already bootstrapped target named `arch-vm`.

```bash
make check
make plan TARGET=arch-vm
make sync TARGET=arch-vm
make logs TARGET=arch-vm
```

For recovery, inspect `make backups TARGET=arch-vm` and use `make rollback TARGET=arch-vm` with the current deployment head. Stop any running watcher before rollback and align its source theme before restarting. See [theme selection and customization](design.md), [bootstrapping](installation.md), [recovery](troubleshooting.md), and the [roadmap](roadmap.md).

## One-command watcher and live verification follow-up

Added executable `dev.sh` and routed `make dev` through it. The entrypoint selects a local ignored target, authenticates once interactively with OpenSSH, shares a private temporary control socket across SSH/rsync, synchronizes initially, regenerates stale Lua/theme output when needed, and watches subsequent changes. Normal termination closes the master and cleans the monitor/socket directory. No password, private key or machine address is added to tracked files; no remote authorized key is installed. `TARGET`, `HYPR_TARGET` or --target can override the default alias.

Local verification now has **58 passing tests**, including the root entrypoint, execution from another directory, automatic Lua generation, shared SSH routing, connection cleanup and blank compositor-error handling. `make check` passed; ShellCheck/shfmt remain unavailable. Local real-generation tests used the existing Lua library through a temporary runner; no host interpreter/package was installed. Editing native compositor Lua needs no host interpreter; regenerating framework Lua/theme source requires Lua 5.3+.

On an explicitly authorized Arch VM, the owner approved the complete command `sudo pacman -Syu --needed rsync`; it installed rsync and upgraded Firefox/mbedtls3. Real transfer and native configuration checks passed on Hyprland 0.57.2. A false `[""]` configuration-error rejection exposed and led to fixing blank-line handling; recovery completed, followed by successful initial deployment. The watcher then detected a new Waybar entrypoint and a changed/restored native Lua module, transferred them and reloaded the affected components. Final status showed a successful deployment with no nonempty compositor errors and retained recovery points. The verification watcher/master was stopped after testing. No visual/screenshot or physical-workstation acceptance is claimed.

Waybar's native `config` entrypoint was added to include the existing managed JSON, matching the installed version's official filename discovery. The optional pending LICENSE file is no longer a prerequisite for deployment. Personal target settings remain in an ignored mode-0600 file; this report intentionally contains no address or authentication material.

## Private environment follow-up

Default connection values were moved into ignored `.env` (0600), with a tracked placeholder at the time. The placeholder was later removed in favor of `targets/example.conf`. The watcher and remote CLI resolve the default target from `.env` without shell evaluation; explicitly selected named target files retain precedence. Git ignore/tracked-file exclusion, migration, literal parsing, target selection and wrapper behavior were checked. Passwords remain interactive. This local configuration change made no remote modifications.

## 1. Architecture summary

Bash launchers call a standard-library Python host CLI. It builds a declarative owned-file manifest from component sources plus one profile override. Local structural checks precede read-only SSH planning. A complete snapshot is transferred by rsync into a unique user-owned stage, validated natively where available, backed up and applied under a shared deployment/rollback lock. Reload routing uses the selected compositor's environment and processes. A foreground inotify watcher reconciles content changes, serializes deployment and retries transport failures with bounded backoff.

See [architecture](architecture.md) for transaction boundaries and failure behavior. Python is justified for literal/JSON parsing, checksums, path confinement, file replacement, durable journals and process orchestration; it has no third-party runtime dependencies. Unneeded empty script categories, icons/fonts directories and test fixture files were omitted. Procedural fixture generation and two focused workers avoid placeholder wrappers.

## 2. Implemented functionality

- Safe literal target parsing, multiple ignored targets, configurable default target and explicit instance selection.
- Strict OpenSSH trust, argument-protected rsync, user-owned staging and checksum verification.
- Owned-file initial/incremental deployment, updates, creation/deletion, adoption of existing exact files with preimage backup, drift refusal and preservation of unrelated files.
- Dry-run plans without staging/lock/backup/config writes; installer dry-run for either profile on Ubuntu.
- Shared flock, durable applying/restoring state, preimage backups, metadata, events, retention, current-head rollback, interrupted apply/restore recovery and automatic recovery after confirmed runtime compositor errors.
- Recursive watcher with 400 ms default debounce, new-directory reconciliation, changes during deployment, editor-save behavior, transport retry and SIGINT/SIGTERM monitor cleanup.
- Component registry and session-aware Hyprland, Waybar, Kitty and Mako reloads; safe next-launch/manual handling for Wofi, Hyprpaper, Hyprlock, Hypridle and environment settings.
- Missing/ambiguous session handling with explicit runtime skips; UID-owned runtime/socket discovery and process environment matching.
- Modular Lua compositor configuration, functional terminal/launcher/close/workspace/media shortcuts, normal user-local overrides and VM/workstation behavior overrides.
- Neutral semantic tokens, deterministic templates and stale-generation detection.
- Declarative official/AUR package groups, explicit full-upgrade approval, Pacman confirmation, --needed, configuration-only installation and opt-in selected AUR helper.
- Host/target diagnostics, structured timestamped console logging, DEBUG/NO_COLOR support, retained deployment events and explicit screenshot capture.
- Documentation, AGENTS.md, six valid skills and 54 local automated tests.

## Lua source follow-up

Added framework Lua sources for Hyprpaper, Hypridle and Hyprlock. `make generate` / `make theme` renders their native `.conf` runtime artifacts; Hyprlock's former `.conf.in` template was replaced by Lua. Source/renderer/theme/body provenance hashes allow read-only checks to reject stale output without executing Lua. Generator-only sources stay out of deployment. See [lua-configuration.md](lua-configuration.md).

Generation and all 54 tests were executed using the system's installed Lua 5.4 shared library through a temporary development runner outside the repository. No Lua package or executable was installed. For normal use, explicitly install `lua5.4` or set `LUA` to a trusted interpreter. Bare `make check` passed without a Lua CLI. Native component/live-target acceptance remains unverified.

## 3. Final repository tree

The complete implementation file tree appears at the end of this report. Existing Git/runtime permission metadata and ignored bytecode are excluded.

## 4. Important design decisions

Hyprland support is deliberately gated to 0.57.x Lua, based on the pinned upstream example and CLI source. An existing legacy entrypoint is refused rather than silently migrated. Native checking runs against staged imports and a private runtime directory. A successful transfer does not prove that the compositor accepted the configuration; runtime `configerrors` is checked after reload.

Ownership is per-file, not per-directory. All target config writes remain under standard ~/.config and state remains inside HOME. Symlinks and special files are rejected. Multi-component deployment is not globally atomic; per-file atomic replacement plus preimages and an interrupted-transaction journal provide recovery. Rollback restores successive current heads; it will not silently discard local edits or newer deployment history. A disconnected target has unknown outcome.

No dependency installation is coupled to synchronization. No runtime commands use sudo/root, and no command starts locking/suspension automatically. Wallpaper selection and active idle policy remain intentionally unconfigured until reviewed.

## 5. Created Codex skills

All six passed the skill-creator quick validator:

- `.agents/skills/hyprland-config/SKILL.md`
- `.agents/skills/desktop-components/SKILL.md`
- `.agents/skills/theme-development/SKILL.md`
- `.agents/skills/arch-dependencies/SKILL.md`
- `.agents/skills/remote-deployment/SKILL.md`
- `.agents/skills/desktop-debugging/SKILL.md`

Each contains name/description YAML, preliminary checks, file pointers, workflow, validation, failure modes, restrictions and completion criteria. Invoke with `$skill-name`. Start a new Codex session to refresh skill discovery; no global configuration is needed. The protected .agents mount required approved host filesystem access to write these requested files; nothing outside the requested project was configured.

## 6. Available Makefile commands

`help`, `doctor`, `check`, `test`, `lint`, `format-check`, `targets`, `status`, `dev`, `sync`, `plan`, `reload`, `backups`, `rollback`, `logs`, `screenshot`, `install-plan`, `install`, `theme`, `generate`.

Selectors: TARGET or HYPR_TARGET, COMPONENT, PROFILE for local installation, BACKUP, DEBOUNCE and INSTALL_FLAGS. Remote PROFILE is read from the selected target file. Run `make help` for descriptions.

## 7. Executed tests and checks

| Check | Actual result |
|---|---|
| `make test` | **54 passed**, approximately 13 seconds with LUA selecting a temporary runner backed by the installed Lua 5.4 library |
| `make check` | Passed; local luac check explicitly skipped because luac is absent |
| Python AST syntax checks | Passed |
| Bash syntax (`bash -n` through check) | Passed for both launchers |
| Six skill quick validators | All valid |
| `make help`, `make targets` | Passed |
| `make install-plan` | Passed for workstation |
| `make install-plan PROFILE=vm` | Passed |
| `./install.sh --help` | Passed |
| `make doctor` | Exit 2: required ShellCheck is missing; optional shfmt also missing; target checks skipped because no target is selected |
| `make lint` | Exit 2: ShellCheck is unavailable; no lint-pass claim |
| `make format-check` | Exit 2: shfmt is unavailable; no formatting-pass claim |
| Real Arch/native compositor, package installation, SSH, rsync network transfer and screenshots | Not executed |

Tests exercise target parsing/injection rejection, package parsing/duplicates, profiles, theme generation, ownership manifests, logging, runtime routing and session ambiguity. Integration coverage includes real temporary-file transactions, initial/incremental deployment, managed modifications/creation/deletion, existing-file adoption, unrelated files, dry plans, failed transfer/checksum/validation, partial application, automatic recovery, interrupted rollback, drift, corrupted backup rejection, retention and shared locking. Full CLI tests use fake SSH/rsync/native binaries with temporary repositories/homes. Watcher tests use real inotifywait, simulate transport recovery and changes during apply, and check cleanup. Installer tests mock package commands to verify explicit upgrade approval, AUR opt-in, helper selection, missing helper, repository failure, config-only behavior and root refusal.

Native binaries are simulated in these tests. They do not prove that Hyprland/GTK/component parsers accept every supplied option. The execution environment reported Ubuntu 26.04.1 and Python 3.14.4, although Ubuntu 24.04/Python 3.12 is the intended host baseline; that exact host baseline still needs testing.

## 8–11. Limitations, compatibility, security and unverified work

[Compatibility](compatibility.md) records observed package versions and official source links. [Package provenance](package-sources.md) lists each manifest entry. Upstream documentation and official package pages were inspected; a live target version was not. Supported Hyprland range: 0.57.x Lua only. Observed versions include Waybar 0.16.0, Kitty 0.51.1, Wofi 1.5.3, Mako 1.11.0, Hyprpaper 0.8.5, Hyprlock 0.9.7 and Hypridle 0.1.8. These are observations, not pinned or tested binary versions.

The remaining verification/limitations are explicit:

- First real Arch/VirtualBox and workstation deployments, GPU behavior and actual component visuals require live acceptance.
- ShellCheck, shfmt and local Lua syntax checks could not execute because their tools are absent.
- Only strict JSON is accepted for Waybar; JSONC is explicitly rejected pending an appropriate parser.
- CSS/Hyprlang checks cover text structure and braces, not native semantics. Native standalone validation is integrated for Hyprland; other component acceptance needs runtime review.
- Signals prove delivery, not visual acceptance. Missing processes, no/ambiguous session, nonstandard user buses or absent process environment metadata can require manual reload.
- Standard ~/.config, Linux /proc and conventional /run/user/UID are required. XDG_STATE_HOME is supported only inside HOME. Symlink-based dotfile layouts are refused.
- Hyprpaper has no selected image; idle listeners are absent and hypridle is not autostarted. No advanced design, shell framework, GPU/monitor tuning or physical migration was implemented.
- The already running compositor must use the explicit managed Lua entrypoint. User-local overrides are excluded from staged validation and can cause runtime errors that managed rollback cannot repair.
- State is journaled with fsynced file contents but no directory fsync power-loss guarantee. Abandoned stages and failure/restoration diagnostics are retained for manual inspection. Successful backup retention limits how far head-by-head rollback can go.
- AUR pages denied automated access, so Chrome/VS Code/Spotify availability is unverified. Review current PKGBUILDs and helper behavior before opt-in. Telegram's official package was verified.
- System services, drivers, display manager, login shell, partitions, bootloader, SSH daemon policy and sudo policy are never configured automatically.
- License selection remains pending the owner. No artwork/fonts are downloaded or bundled from third parties.

Security controls include literal parsing, strict host keys, validated paths/permissions, no broad directory deletion, no eval, no shell-sourced target files, no secret logging, no automatic privileged operations and no root AUR/graphical commands. Same-UID malicious filesystem races are outside this model; keep the trusted repository and user-owned state private. See [security](security.md).

## 12. Exact Ubuntu commands

Run in the repository after explicitly choosing to install the documented tools:

```bash
sudo apt update
sudo apt install bash git openssh-client rsync inotify-tools make shellcheck shfmt python3
# Lua component generation and optional local Lua syntax checking:
sudo apt install lua5.4
make doctor
make check test lint format-check
```

The commands above are instructions, not commands executed during implementation.

## 13. Exact Arch commands

From the normal user's console on an already installed Arch machine:

```bash
sudo pacman -Syu --needed openssh rsync python bash coreutils util-linux
sudo systemctl enable --now sshd
ip -brief address
install -d -m 700 ~/.local/state/hypr-framework
```

Copy this repository into a user-owned target directory through a reviewed transfer. From that directory:

```bash
./install.sh --profile vm --dry-run
./install.sh --profile vm --approve-upgrade
Hyprland --config "$HOME/.config/hypr/hyprland.lua"
```

If dependencies already exist, use `./install.sh --profile vm --config-only`. For future physical installation, replace vm with workstation. `--approve-upgrade` authorizes the full upgrade; Pacman still asks for confirmation. Review existing legacy entrypoints before migration. Optional apps/AUR procedures and service choices are in [installation](installation.md).

## 14. Configure the first SSH target

On Ubuntu, use the actual normal username/address/port in place of the uppercase tokens:

```bash
# Only if no suitable SSH key already exists:
ssh-keygen -t ed25519
# Verify the displayed host fingerprint through the target console first.
ssh-copy-id -p 22 USER@ADDRESS
ssh -p 22 USER@ADDRESS true
```

Manually add this reviewed alias to ~/.ssh/config:

```sshconfig
Host arch-vm
    HostName ADDRESS
    User USER
    Port 22
    IdentityFile ~/.ssh/id_ed25519
    IdentitiesOnly yes
```

For VirtualBox NAT forwarding, use HostName 127.0.0.1 and host port 2222 after creating the corresponding guest port-22 forwarding rule. Bridged mode uses the guest LAN address. No network mode is configured by the framework.

```bash
cp targets/example.conf targets/arch-vm.conf
```

Edit the ignored copy: TARGET_NAME=arch-vm, SSH_HOST=arch-vm, SSH_PORT matching the alias, PROFILE=vm. Leave SSH_USER/SSH_IDENTITY empty to use OpenSSH config. INSTANCE is optional when exactly one compositor is running. STAGING_DIR remains staging and RETAIN_BACKUPS defaults to 10. Values are literal, without shell quotes. Multiple target files are supported. Do not commit machine settings or keys.

## 15. First deployment

After installing target dependencies and retaining console/TTY access:

```bash
make doctor TARGET=arch-vm
make status TARGET=arch-vm
make plan TARGET=arch-vm
make sync TARGET=arch-vm
make logs TARGET=arch-vm
```

Inspect runtime messages, not just the command exit code. Missing/ambiguous sessions permit file deployment but do not produce a successful graphical reload claim. Start the managed Lua entrypoint explicitly and resolve INSTANCE if needed.

## 16. Live development

```bash
make dev TARGET=arch-vm
# Configurable debounce:
make dev TARGET=arch-vm DEBOUNCE=0.4
# After editing semantic tokens/templates:
make theme
# Explicit operations:
make reload TARGET=arch-vm COMPONENT=waybar
make screenshot TARGET=arch-vm
```

Use Ctrl-C to stop. Package changes are notifications only. `export HYPR_TARGET=arch-vm` sets a local default without hardcoding it in the repository.

## 17. Recovery commands

```bash
make status TARGET=arch-vm
make logs TARGET=arch-vm
make backups TARGET=arch-vm
make rollback TARGET=arch-vm
# To select a printed current recovery point:
make rollback TARGET=arch-vm BACKUP=ACTUAL_BACKUP_ID
```

A disconnected target must be inspected after connectivity returns. If SSH is unavailable, switch to a TTY, log in as the same user and run from a target copy of this repository:

```bash
printf '%s\n' '{"action":"backups"}' | python3 -B scripts/deploy/target_agent.py
printf '%s\n' '{"action":"rollback","backup":"latest"}' | python3 -B scripts/deploy/target_agent.py
```

Rollback restores files without requiring a GUI. Its runtime reload can still fail separately. Preserve local edits and diagnostics before manual intervention; never replace the entire ~/.config directory. See [troubleshooting](troubleshooting.md).

## Complete implementation tree

```text
.
├── .agents/
│   └── skills/
│       ├── arch-dependencies/
│       │   └── SKILL.md
│       ├── desktop-components/
│       │   └── SKILL.md
│       ├── desktop-debugging/
│       │   └── SKILL.md
│       ├── hyprland-config/
│       │   └── SKILL.md
│       ├── remote-deployment/
│       │   └── SKILL.md
│       └── theme-development/
│           └── SKILL.md
├── .editorconfig
├── .gitignore
├── .shellcheckrc
├── AGENTS.md
├── CHANGELOG.md
├── Makefile
├── README.md
├── assets/
│   └── wallpapers/
│       └── README.md
├── config/
│   ├── environment.d/
│   │   └── 60-hypr-framework.conf
│   ├── hypr/
│   │   ├── hyprland.lua
│   │   └── modules/
│   │       ├── animations.lua
│   │       ├── autostart.lua
│   │       ├── decoration.lua
│   │       ├── environment.lua
│   │       ├── general.lua
│   │       ├── input.lua
│   │       ├── keybindings.lua
│   │       ├── monitors.lua
│   │       ├── theme.lua
│   │       ├── theme.lua.in
│   │       ├── windows.lua
│   │       └── workspaces.lua
│   ├── hypridle/
│   │   ├── hypridle.conf
│   │   └── hypridle.lua
│   ├── hyprlock/
│   │   ├── hyprlock.conf
│   │   └── hyprlock.lua
│   ├── hyprpaper/
│   │   ├── hyprpaper.conf
│   │   └── hyprpaper.lua
│   ├── kitty/
│   │   ├── kitty.conf
│   │   ├── theme.conf
│   │   └── theme.conf.in
│   ├── mako/
│   │   ├── config
│   │   └── config.in
│   ├── waybar/
│   │   ├── config
│   │   ├── config.json
│   │   ├── style.css
│   │   └── style.css.in
│   └── wofi/
│       ├── config
│       ├── style.css
│       └── style.css.in
├── dev.sh
├── docs/
│   ├── architecture.md
│   ├── compatibility.md
│   ├── configuration.md
│   ├── development.md
│   ├── implementation-report.md
│   ├── installation.md
│   ├── lua-configuration.md
│   ├── package-sources.md
│   ├── roadmap.md
│   ├── security.md
│   └── troubleshooting.md
├── install.sh
├── packages/
│   ├── aur/
│   │   ├── applications.txt
│   │   └── development.txt
│   └── pacman/
│       ├── core.txt
│       ├── desktop.txt
│       ├── development.txt
│       └── optional.txt
├── profiles/
│   ├── vm/
│   │   └── profile.lua
│   └── workstation/
│       └── profile.lua
├── scripts/
│   ├── deploy/
│   │   └── target_agent.py
│   ├── dev/
│   │   └── framework.sh
│   ├── framework.py
│   └── lib/
│       ├── common.py
│       ├── components.json
│       └── render-component.lua
├── targets/
│   └── example.conf
├── tests/
│   ├── __init__.py
│   ├── fixtures/
│   │   └── README.md
│   ├── integration/
│   │   ├── __init__.py
│   │   ├── test_host_workflow.py
│   │   └── test_transactions.py
│   └── unit/
│       ├── __init__.py
│       ├── test_foundation.py
│       ├── test_installation.py
│       └── test_lua_components.py
└── themes/
    └── default/
        ├── README.md
        └── theme.conf
```
