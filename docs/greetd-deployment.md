# Login deployment, validation and recovery

The installed activation command is `sudo /usr/bin/python3 -I /usr/lib/pr-hypr/activate.py`. Run it as the intended desktop user through sudo, after managed user configuration has been synchronized. `make dev` already follows that order. Regular `make sync` and watch events only stage user-owned examples; they never modify `/etc` or install packages. Regular `./install.sh --with-system-ui --approve-upgrade` installs the package and user configuration; run the activation command separately to select the login manager.

## Root cause and permanent fix

The previous `greetd.toml.in` emitted a TOML multiline literal, starting and ending with three apostrophes. Python's TOML parser correctly accepted it. greetd 0.10.3 instead uses `inish::parse`, followed by `enquote::unquote` for quoted strings. Its single-string quoting rules do not implement TOML multiline literals. The extra apostrophes are interpreted as illegal quote characters inside a single quoted value. The error is raised while reading `default_session.command`, before tuigreet, PAM, Hyprland or Plymouth runs. The observed message matches that source path; the affected VM's installed binary has not been tested from this checkout.

The shared TOML/INI subset now contains only `command = "/etc/greetd/pr-hypr-greeter.sh"`. The greeter script passes the greeting, width, time and dark black/red/white/gray theme directly as arguments to `/usr/bin/tuigreet`. Rendering uses `shlex.quote` for the whole greeting. Apostrophes, nested quotes, Unicode, dollar signs, backticks, whitespace and shell punctuation remain literal data. Catalog messages remain single-line, at most 160 characters, with control characters rejected. Edit `themes/default/messages.json` to override the `login` category and run `make theme`; edit `config/system-ui/greeter.sh.in` for supported palette changes. Other components retain their existing stricter native text rules.

Tuigreet's `--cmd` contains only `/etc/greetd/pr-hypr-session.sh`. greetd starts that executable after authentication. Only then does the script expand the authenticated user's `${HOME}` and pass `${HOME}/.config/hypr/hyprland.lua` as one argument to `/usr/bin/Hyprland`. Installation never substitutes root's HOME. The script refuses an absent, relative or empty HOME and an unreadable user configuration. No eval or shell command construction is used for greeting data.

Documentation/source checks performed on 2026-12-03, separately from runtime tests:

- [greetd 0.10.3 configuration parser](https://github.com/kennylevinsen/greetd/blob/0.10.3/greetd/src/config/mod.rs): file parsing precedes the CLI VT override and server initialization. No supported configuration-check flag exists in this version.
- [Arch greetd configuration manual](https://man.archlinux.org/man/greetd.5.en): the session command runs through a POSIX shell in its session context.
- [Tuigreet 0.11.1 documentation](https://github.com/tuigreet/tuigreet/blob/0.11.1/README.md) and [configuration schema](https://github.com/tuigreet/tuigreet/blob/0.11.1/crates/tuigreet-config/src/schema.rs): time, width, greeting, command and theme support. [Arch's package](https://archlinux.org/packages/extra/x86_64/greetd-tuigreet/) was 0.11.1-2 when checked.

## Preflight and transaction

Preflight finishes before active configuration is modified:

1. Check Arch package presence, required absolute executables, root-owned non-writable system paths, the unprivileged greeter/nobody accounts, and the intended sudo user's Hyprland configuration.
2. Parse TOML with `tomllib` and require the exact project configuration shape. System activation requires Python 3.11+; the host framework still supports Python 3.10.
3. Run the actual installed greetd parser against a temporary candidate as `nobody`, with no terminal and a clean environment. A deliberately invalid `--vt pr-hypr-invalid-vt` override produces a known error **after** file parsing and **before** daemon initialization. A known-valid baseline must reach this boundary and a malformed negative control must fail before it. Required flags are discovered from the installed executable. There is no version whitelist: a release is accepted when this isolated capability probe succeeds, and rejected before writes when the boundary cannot be verified. This tests parser acceptance, not service startup or PAM.
4. Discover required tuigreet options in installed `--help` output from both stdout and stderr, then ask its actual option parser to parse the candidate arguments in help mode. No version string or release whitelist is used. Missing options and rejected arguments still abort before writes. Help mode is not a color validator: a conservative Ratatui color/component allowlist separately rejects unsupported values. Portable named colors and `#RRGGBB` are accepted; actual console color rendering still needs visual review.
5. Run `sh -n` on temporary launcher scripts. Verify the vendor unit plus copied existing drop-ins and the candidate override using `systemd-analyze verify`. Competing ExecStart drop-ins and custom/masked unit replacements require manual review.

Activation, boot verification and recovery share a root-only flock under `/var/lib/pr-hypr/system-ui`. Each transaction creates a new `backup-*` directory; it never replaces an older backup. Preimages include the managed greetd TOML, launchers, project override, boot-check units/timer link, display-manager selection, default target, and any separately planned splash files. Unmodified vendor configurations and unrelated overrides remain untouched. Modern journals record original UID/GID/mode and SHA-256; recovery checks all regular preimages before its first write. Legacy backups created before this change lack those integrity/ownership records.

The durable `pending` pointer precedes writes. The recovery timer is armed before boot/login edits. Files are replaced individually using temporary files, fsync and rename; symlink replacements also fsync their directory. This is a journaled multi-file transaction, not a globally atomic filesystem operation. Applying an override or selecting the graphical target does not restart the current display manager. Existing service enablement and running graphical sessions are preserved. An independently enabled competing manager causes rollback.

After applying, activation reloads systemd, checks effective greetd ExecStart and verifies the installed units. A failure immediately restores preimages, selection, target and recorded auxiliary service changes. Failed rollback retains recovery state and reports TTY commands. A successful apply publishes `awaiting-boot` and reports startup as **UNVERIFIED**. Identical repeated activation preserves that recovery point; a different login deployment is refused until boot verification or rollback.

## Bounded boot verification

At the next boot, `pr-hypr-login-check.timer` runs the recovery command about 45 seconds after boot. The check observes greetd six times over 15 seconds, requiring running/success state, zero systemd restarts, and a live greeter or graphical session. It also checks this boot's greetd journal for known configuration and start-limit errors. Recovery startup checks scope journal inspection to that particular start attempt so the original failure does not invalidate a restored service. A successful observation records `healthy` and clears `awaiting-boot`. This does not certify passwords, PAM policy, an authenticated Hyprland session, GPU behavior or indefinite future uptime.

If files were only partially applied, or startup fails, the guard restores the transaction. With no graphical session, it tries the restored selected manager once. If none exists or restored greetd fails, it configures minimal tuigreet/Hyprland login and tries it once. With an existing graphical session, or unknown session state, it restores files and defers service activation. A `boot-attempted` marker prevents repeated automatic recovery attempts. Inspect logs and use explicit recovery if power loss interrupts the guard itself; there is no unbounded reboot/restart loop.

No getty, password, PAM stack, shell initialization, disk-unlock policy or authentication settings are changed. TTY access remains available. A system that cannot reach userspace because of disk, kernel, bootloader or initramfs damage cannot run this guard. Splash handling still rejects unsupported signing/unlock layouts and restores its recorded files on failure; it cannot guarantee recovery from power loss during external boot-tool writes. Keep a VM snapshot or bootable rescue medium for boot-component testing.

## Offline TTY recovery

Switch to a spare TTY (usually Ctrl+Alt+F2 or F3), log in with the normal account, and inspect:

```bash
sudo systemctl status greetd pr-hypr-login-check.service --no-pager
sudo journalctl -b -u greetd -u pr-hypr-login-check.service --no-pager
sudo cat /var/lib/pr-hypr/system-ui/activation.log
sudo ls /var/lib/pr-hypr/system-ui/
```

Restore the pending, awaiting-boot, or latest recovery point:

```bash
sudo /usr/bin/python3 -I /usr/lib/pr-hypr/activate.py --rollback
```

Rollback restores files and reloads systemd without terminating a graphical session. An already-restored recovery point is refused to avoid replaying an obsolete backup. If the previous configuration was already broken, no backup exists, or an integrity check fails, configure emergency login:

```bash
sudo /usr/bin/python3 -I /usr/lib/pr-hypr/activate.py --minimal
```

This explicit fallback preserves emergency preimages and existing backup directories, selects greetd/graphical.target, and disables the automatic guard. It temporarily removes project visual customization and uses the installed Hyprland default entrypoint. Restore managed customization with normal activation after diagnosing the cause. It still needs installed executables, an unprivileged greeter, working PAM and a greetd executable supporting the isolated parser probe; it needs no network.

Alternatively, `--disable-login` validates `/etc/greetd/greetd.conf` (or `config.toml` when absent) with the native parser, backs up the project override, then removes only that override and the timer link to select the vendor command. Use it after resolving an interrupted transaction. The native parser probe alone does not certify arbitrary vendor session commands; review their executables before starting them.

Only from a TTY, after ensuring no graphical users are logged in, start the restored selected manager:

```bash
loginctl list-sessions
sudo systemctl reset-failed display-manager.service
sudo systemctl restart display-manager.service
```

The restart is a deliberate operator action; it terminates any sessions owned by that manager. If the recovered selection is multi-user.target with no manager, use `--minimal` first. If both scripted recovery paths fail (for example an unavailable parser probe or disk failure), inspect the retained backup directory and fix the reported prerequisite from TTY before retrying. Do not remove backups or the pending journal to force a new installation through.

## Disposable VM lifecycle verification

These are manual integration steps, **not executed in this development environment**:

1. Snapshot a clean Arch VirtualBox VM. Keep a normal sudo account, working spare getty and SSH. Record `pacman -Q greetd greetd-tuigreet hyprland python`, the current manager/default target and file ownership. Provision through `make dev`, or the explicit local installer plus activation. No host configuration should be copied directly into `/etc`.
2. Confirm candidate validation passes and `awaiting-boot` exists. Run activation again; confirm the backup pointer does not change and the current graphical/SSH session survives.
3. Reboot manually. Wait at least 60 seconds, inspect `journalctl -b -u greetd -u pr-hypr-login-check.service`, `systemctl show greetd -p Result -p NRestarts`, the `healthy` record and cleared `awaiting-boot`. Verify the VOID greeting/palette, authenticate, and verify Hyprland uses the normal user's Lua configuration. Log out and back in.
4. Upgrade from an existing working manager and from the original broken project configuration. Verify saved UID/GID/modes and original selection, then test explicit rollback from TTY. Verify a working vendor login can be selected with `--disable-login`.
5. In the disposable VM only, inject a failing greetd launcher after apply and before reboot. Verify the boot guard restores the original manager or chooses the emergency fallback once, records the failure, and does not loop. Repeat with no prior display manager. Verify getty recovery throughout.
6. In separate snapshots, interrupt activation after the journal is written, then after guard installation, and during file apply. Verify a subsequent deployment refuses unresolved state and that boot/TTY rollback restores recorded preimages. Interrupt rollback and retry it. Test a read-only/full destination and corrupted preimage; verify clear recovery instructions and no success report.
7. Reject malformed TOML, the original triple-quoted command, unsupported options/colors, missing executables, unsafe modes and a missing user Lua file before active files change. Test quoted/custom greetings and confirm no greeting text executes. Review console RGB limitations visually.
8. Test supported GRUB and systemd-boot splash layouts separately, including encrypted root and unsigned UKI where available. Confirm unsupported signed/TPM layouts skip splash changes without blocking validated login configuration. Never claim these boot tests passed merely because local mocks passed.

## Implementation file inventory

| Area | Files |
| --- | --- |
| Login configuration | Changed `config/system-ui/greetd.toml`; removed `config/system-ui/greetd.toml.in`; added `config/system-ui/greeter.sh.in`, generated `greeter.sh`, `session.sh`, `pr-hypr-login-check.service`, `pr-hypr-login-check.timer` |
| Activation and distribution | Changed `scripts/lib/system_ui.py`, `scripts/lib/provision.py`, `scripts/framework.py`, `scripts/deploy/target_agent.py`, `packaging/system-ui/PKGBUILD` |
| Literal greeting rendering | Changed `scripts/lib/common.py`, `scripts/lib/theme.py`; regenerated provenance headers in `config/hyprpaper/hyprpaper.conf`, `config/hypridle/hypridle.conf`, `config/hyprlock/hyprlock.conf` (native bodies unchanged) |
| Regression coverage | Added `tests/unit/test_login_transaction.py`, `tests/unit/test_provision.py`, `tests/fixtures/greetd-original.toml`; changed `tests/unit/test_installation.py`, `tests/integration/test_host_workflow.py` |
| Documentation | Added this guide; changed `README.md`, `docs/system-ui.md`, `docs/security.md`, `docs/architecture.md`, `docs/compatibility.md`, `docs/installation.md`, `CHANGELOG.md` |

Review of adjacent components retained the existing conservative splash planning, disk-unlock hook ordering, GRUB menu verification, UKI signing/TPM exclusions, and user-level Hyprland validation. The directly related change is that the system UI journal now also checks boot-file preimage hashes and restores UID/GID/mode. No bootloader policy, authentication or shell startup rewrite was introduced.
