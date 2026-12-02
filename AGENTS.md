# Project instructions

Hyprland Personal Desktop Framework builds an Ubuntu-edited, Arch-targeted desktop through managed SSH/rsync deployment. The repository now includes the Obsidian visual theme as well as deployment infrastructure. Preserve the coordinated design and conservative VM behavior. Custom shell frameworks and hardware migration require separate scope.

## Working map

- `config/`: managed component sources; `*.in` templates and framework component Lua sources render through `make theme` / `make generate`; see docs/lua-configuration.md.
- `themes/default/theme.conf`: semantic tokens (JSON); profiles override common Lua behavior.
- `packages/`: reviewed Pacman/AUR lists; installations are independent of sync.
- `scripts/lib/common.py`: parsing, registry, manifest generation.
- `scripts/deploy/target_agent.py`: confined remote transactions, backup journal and runtime routing.
- `scripts/framework.py`: CLI, SSH/rsync orchestration, diagnostics, watcher and installer.
- Ignored `.env`: default local connection settings, safely parsed as literal data. `targets/example.conf` documents optional named targets; real target files are ignored.
- `tests/`: standard-library tests with temporary homes and mocked component commands.
- `docs/`: architecture, compatibility, bootstrap, recovery and operational limitations.

## Mandatory agent rules

1. Inspect existing implementation before modifying it. If `.codegraph/` exists, use `codegraph explore` or the CodeGraph MCP tool before text search or code reads to locate/understand code. Do not initialize indexing.
2. Consult relevant `.agents/skills/*/SKILL.md` for specialized tasks.
3. Prefer official upstream/Arch documentation over third-party configurations.
4. Never invent unsupported Hyprland settings.
5. Verify version-specific syntax; current implementation accepts 0.57.x Lua only. Record documentation checks separately from live tests.
6. Do not introduce unnecessary dependencies. Bash entry points and Python standard library are the complete runtime; no containers.
7. Do not bypass managed deployment. Individual manifest paths are the ownership boundary.
8. Do not edit remote configuration directly during normal development.
9. Do not modify unrelated files, adopt entire directories, or delete unknown paths.
10. Do not perform destructive system operations.
11. Do not install packages without explicit authorization. Never install on watch events. Full upgrades require the documented explicit flag and Pacman confirmation.
12. Run relevant validation and tests after changes: `make check test lint format-check` as applicable.
13. Clearly report failed or skipped checks and missing tools.
14. Update documentation when behavior changes.
15. Keep visual design separate from functional configuration; regenerate and check theme outputs.
16. Preserve VM and workstation compatibility without hardcoded connectors/GPU flags.
17. Never pretend that remote tests passed when the target is unavailable.
18. Never expose secrets or private machine information. Do not print arbitrary environment values.
19. Do not commit or push unless requested.
20. Keep implementation changes focused on the requested phase.

## Conventions and verification

Use strict Bash with quoted arguments, arrays where useful, four-space indentation and standard-library Python >=3.10. No `eval`, shell-sourced target files, disabled host-key checks, password capture, generic kill-all, sudo in runtime operations, or automatic reboot/logout. Remote operations require a configured target and session authorization. Tests must use temporary homes and mocked SSH/package/component commands; live tests are opt-in. Test observable recovery and ownership boundaries rather than matching implementation text. Keep logs and local target settings out of Git.

Normal workflow: edit, `make theme` if tokens/templates changed, `make check test`, `make plan TARGET=alias`, then authorized `make sync` or `make dev`. All target state lives under the user's XDG state directory, within HOME. Configuration destinations are confined to `~/.config`. Multi-file transactions are journaled, not globally atomic. See `docs/architecture.md` before changing recovery behavior.

Commands: `make help doctor check test lint format-check targets status display dev deploy sync plan reload backups rollback logs screenshot install-plan install theme generate`. `COMPONENT`, `TARGET`, `PROFILE`, `BACKUP`, `DEBOUNCE` select behavior; target-file profiles govern remote deployment. Screenshots require an explicit request. Document new commands, compatibility assumptions, skipped runtime checks and failure/recovery behavior. All repository documentation, configuration comments and UI text must be professional English. Keep the root README concise and operational; detailed guides belong under docs/.
