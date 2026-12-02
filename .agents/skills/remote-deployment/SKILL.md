---
name: remote-deployment
description: Maintain SSH/rsync staging, watcher reconciliation, owned file transactions, backup journals and rollback.
---

# remote-deployment

Use for the task described above within this framework. General repository rules remain in AGENTS.md.

## Preliminary checks and relevant files

Read docs/architecture.md and security.md; inspect target parser, sync/watch and target_agent.Worker. Confirm authorization before target mutations; use isolated temporary homes for tests.

## Workflow

Keep literal parsing and strict SSH trust, unique approved stages, manifest allowlists, checksum validation, shared deployment/rollback flock and full preimage journal before writes. Reconcile watcher events after blocked transfers. Preserve unrelated paths and refuse drift. Distinguish transport unknown outcome from configuration rejection and runtime failure.

## Validation

make check test lint format-check; read-only make plan for a configured target; authorized recovery tests only on a disposable target.

## Failure modes and safety

Never rsync --delete a user config directory, bypass the journal or claim global atomicity. Interrupted applying states require inspection/rollback; arbitrary old backups cannot skip newer heads.

## Completion criteria

Requested behavior is implemented, relevant isolated checks pass or skipped/failed checks are explained, documentation matches behavior, and live verification is explicitly distinguished from local tests. No unrequested system or remote changes are performed.
