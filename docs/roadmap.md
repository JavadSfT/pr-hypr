# Roadmap

| Phase | Current work | Follow-up |
|---|---|---|
| Foundation | Managed installer, two target profiles, component and package declarations, staged SSH deployment, owned-file backups and rollback | Verify a fresh Arch installation and recovery on disposable hardware |
| Design system | Single VOID palette, message catalog, original wallpaper and offline preview | Translated native prompts and visual review on a running target |
| Desktop | Coordinated desktop components, Automatic Kitty Fastfetch with the Arch logo, lock-screen date and phrase, motion presets | Hardware-dependent Waybar indicators, system notifications, idle and suspend policy |
| Development tooling | One-time target package provisioning, existing watcher and reload workflow, isolated tests and repository CI | Verify the new theme on the configured VM, measure compositor effects on hardware, inspect CI results |
| System experience | Staged greetd and Plymouth assets and guest activation procedure | Verify activation, disk unlock, shutdown and recovery on hardware |

The framework uses the existing Bash/Python and Lua layout. Boot/login activation and hardware migration require target verification. See [design](design.md), [compatibility](compatibility.md), and [troubleshooting](troubleshooting.md).
