---
name: desktop-debugging
description: Diagnose compositor errors, session ambiguity, desktop startup and remote runtime failures with TTY recovery.
---

# desktop-debugging

Use for the task described above within this framework. General repository rules remain in AGENTS.md.

## Preliminary checks and relevant files

Read docs/troubleshooting.md, compatibility.md and target_agent.session. Establish SSH/TTY access and inspect make status/logs without modifying the target. Never capture screenshots unless explicitly requested.

## Workflow

Separate connectivity, file validation, compositor acceptance and process behavior. Inspect actual UID runtime directory, hyprctl instances and explicit INSTANCE, then configerrors and component health. Compare expected managed state and backup metadata before any authorized recovery.

## Validation

make check test for code fixes; authorized make reload COMPONENT=... or make rollback; report skipped runtime checks clearly.

## Failure modes and safety

No session or several instances is not permission to guess a compositor. Never run GUI commands as root, kill all processes, reboot, lock/suspend or overwrite the entire config directory.

## Completion criteria

Requested behavior is implemented, relevant isolated checks pass or skipped/failed checks are explained, documentation matches behavior, and live verification is explicitly distinguished from local tests. No unrequested system or remote changes are performed.
