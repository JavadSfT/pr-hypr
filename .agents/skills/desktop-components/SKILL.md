---
name: desktop-components
description: Configure desktop components or add component registry entries and safe session-specific reload behavior.
---

# desktop-components

Use for the task described above within this framework. General repository rules remain in AGENTS.md.

## Preliminary checks and relevant files

Read scripts/lib/components.json and scripts/deploy/target_agent.py reload_components/processes. Inspect installed component version and its official manuals; distinguish standalone, live and structural validation.

## Workflow

Register source/destination/dependencies/validation/reload/restart/health/session/theme fields. Extend the remote allowlist and tests for new destinations. Signal only selected-session UID-owned exact processes. Wofi uses next launch; lock/idle changes must not trigger locking or suspension.

## Validation

make check test lint; authorized component-specific reload followed by component health inspection.

## Failure modes and safety

Missing process environments, no/ambiguous session or unavailable IPC must report a skip or failure; never generic kill-all or duplicate daemon startup.

## Completion criteria

Requested behavior is implemented, relevant isolated checks pass or skipped/failed checks are explained, documentation matches behavior, and live verification is explicitly distinguished from local tests. No unrequested system or remote changes are performed.
