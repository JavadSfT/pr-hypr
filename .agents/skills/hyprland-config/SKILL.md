---
name: hyprland-config
description: Modify modular Hyprland Lua configuration, keybindings and workspace behavior with version-aware validation.
---

# hyprland-config

Use for the task described above within this framework. General repository rules remain in AGENTS.md.

## Preliminary checks and relevant files

Inspect docs/compatibility.md, config/hypr/hyprland.lua, modules and profiles. Query the actual target version only when authorized; otherwise use pinned official v0.57.0 API/source. Confirm whether the running compositor uses the managed Lua entrypoint.

## Workflow

Use hl.config/hl.bind/hl.dsp APIs supported by 0.57.x; keep one responsibility per module and user/hardware overrides last. Preserve terminal, launcher, close and workspace shortcuts. Use the start event for daemon startup, never reload-time spawning.

## Validation

make theme when tokens/templates change; make check test; authorized make plan/sync and inspect configerrors.

## Failure modes and safety

Legacy hyprland.conf, a different running entrypoint, stale generated files or unsupported minor versions require deliberate migration. Never invent options, switch formats silently or alter GPU flags without evidence.

## Completion criteria

Requested behavior is implemented, relevant isolated checks pass or skipped/failed checks are explained, documentation matches behavior, and live verification is explicitly distinguished from local tests. No unrequested system or remote changes are performed.
