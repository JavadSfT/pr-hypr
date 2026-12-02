# Host development

On Ubuntu 24.04, explicitly install tools:

```bash
sudo apt update
sudo apt install bash git openssh-client rsync inotify-tools make shellcheck shfmt python3
make doctor
make check
make test
make lint
make format-check
```

Optional `lua5.4` provides a local `luac` check. The framework uses only Bash and Python standard-library utilities; Bats and external Python libraries are unnecessary. `make doctor` returns nonzero for required tools that are missing and prints commands without installing anything. It reports OS, repository write permission and selected target connectivity. It does not probe unselected targets.

Create the ignored `.env` using the fields in [configuration.md](configuration.md). Run `make deploy TARGET=arch-vm` for one deployment with interactive SSH. With SSH keys or an active control connection, `make plan TARGET=arch-vm` previews changes and `make sync TARGET=arch-vm` applies them. Start `./dev.sh` or `make dev TARGET=arch-vm` for initial sync and recursive change monitoring. The root entrypoint reads its default target from ignored .env, prompts for SSH authentication once, shares that connection for the run, and closes it on exit. It stores no password or new authorized key. `./dev.sh --target other` selects another configured target. `DEBOUNCE=0.4` defaults to 400 ms. Stop with Ctrl-C. Restart `make dev` after changing local target settings or if its shared SSH connection closes. `HYPR_TARGET=arch-vm` supplies the default without hardcoding it; `--target` overrides the environment. `PROFILE` in the target file controls remote deployment; Make's PROFILE controls local installation.

Lua component source and theme edits require `make generate` (alias `make theme`); generation requires Lua 5.3+, installed explicitly with `sudo apt install lua5.4` on Ubuntu if absent. Checked-in outputs are validated by provenance hashes without running Lua during check/plan/sync; the root watcher entrypoint automatically regenerates stale Lua/theme outputs before sync. Direct `scripts/dev/framework.sh dev` preserves manual generation unless `--generate` is passed. Packages never install in response to watch events. Ignored editor files, hidden files, targets, Git metadata, output, backups, logs and tests are outside the managed watch snapshot. Creating/renaming/removing files in managed component directories changes the manifest automatically. Do not place personal or secret files there.

Set `VERBOSE=1` or pass `--verbose` to the CLI for DEBUG diagnostics; `NO_COLOR=1` disables terminal color.

Use `make display TARGET=arch-vm` to inspect the selected Hyprland session’s current resolution, scale and available modes. Use `make reload TARGET=arch-vm COMPONENT=waybar` for an explicit reload without transfer. `make screenshot TARGET=arch-vm` is the only screenshot path and writes to ignored `output/`. `make status` and `make logs` are read-only; logs include known transaction metadata and component state without dumping the environment.

## Testing

`make test` uses unittest and temporary homes. Transaction tests exercise real file copies, hashes, backups, locking and restoration but mock version/semantic checks and runtime commands. Host orchestration tests mock SSH/rsync and installation commands. No tests address a live machine. Do not infer native compositor acceptance from this suite. For opt-in live verification: configure an authorized disposable Arch target, install dependencies explicitly, check versions, launch the explicit Lua entrypoint, run plan/sync, inspect configerrors and components, change a managed file and test rollback, then test the watcher across network reconnection. Screenshots remain manual.

## Project skills

Six repository skills are in `.agents/skills/`. Codex discovers directory-based `SKILL.md` entries with name/description YAML frontmatter; explicitly invoke `$hyprland-config`, `$desktop-components`, `$theme-development`, `$arch-dependencies`, `$remote-deployment` or `$desktop-debugging`. Start a new Codex session after creating these files so the skill catalog is refreshed; files remain directly readable in the current session. No global settings are changed. See [official skill documentation](https://developers.openai.com/codex/skills/).

## Preview and CI

Run `make preview` to generate the offline visual preview or `bin/pr-hypr theme preview void`. This writes only to the ignored `output/` directory. See [design](design.md) for source edits and theme preview.

The repository workflow checks static structure, Bash lint and formatting, selected theme candidates, both installation plans and mocked deployments on Ubuntu. Native compositor, live SSH, boot and visual acceptance remain separate checks.

## Install packages before watching

Run `./dev.sh --provision --approve-upgrade` from an interactive terminal to upgrade and install the target profile's official packages before the first sync. Pass `--with-apps --with-development --with-aur --aur-helper paru` to add both application groups and their AUR packages through the installed helper. Add `--with-system-ui` to install the greeter and splash dependencies and the local VOID system UI package. Preview the package plan locally by adding `--dry-run`.

A package failure stops before configuration synchronization. Subsequent watch events use the normal transaction and reload path. See [installation](installation.md) for target prerequisites and [system UI](system-ui.md) for activation and recovery.
