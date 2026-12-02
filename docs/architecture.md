# Architecture and ownership

The host renders deterministic theme outputs, builds a SHA-256 manifest, validates source structure and compares remote managed state. It transfers only a complete managed snapshot with rsync to a unique user-owned staging directory. Python's standard library is used for safe literal parsing, JSON, checksums, atomic writes, filesystem confinement and durable journals; Bash remains the user-facing entry point. This avoids brittle shell quoting and ad hoc JSON parsing without adding an application runtime or framework.

A component registry defines source, destination, dependencies, validator, reload/restart/health strategy, theme consumption and graphical requirements. Registry changes require updating the remote destination allowlist and reload routing and their tests. Detection compares individual content hashes and modes, including managed deletions and profile overrides. Changes in shared theme templates generate different component files, so only consumers whose outputs change reload. Dependency changes notify the watcher but never install packages.

## Development startup

`make dev` uses an interactive SSH connection to ensure the selected guest's official, AUR and VOID system UI packages. It applies the normal user deployment and runs the root-owned activation program installed by the VOID package before starting the watcher. System activation uses a separate root-only recovery journal; the watcher and regular sync keep their original user-level ownership boundary.

## Transaction boundaries

1. Local structural validation and remote read-only plan (SSH connectivity is checked here).
2. Unique staging directory preparation and rsync transfer; no live configuration writes on transfer failure.
3. Target lock shared with rollback; reject unresolved interrupted transactions.
4. Version/legacy-format checks, checksum verification, `luac -p`, JSON parsing and isolated `Hyprland --verify-config`.
5. Complete preimage backup and ready metadata, then durable applying journal including intended postimages.
6. Per-file temporary write, fsync and atomic replacement, or deletion of a formerly owned file.
7. Affected session reloads, runtime Hyprland `configerrors`, and final checksums.
8. Current state publication, success metadata, retention and stage cleanup.

This is not a globally atomic multi-file deployment. Hyprland may notice individual writes before explicit reload. Rollback records a restoring journal before changing files, allowing an interrupted restore to resume. A process, kernel or power failure may interrupt the sequence; the journal survives and the next deployment refuses to proceed. No guarantee is made about filesystem durability after sudden power loss (directory fsync is not implemented). Use `make backups`, `make logs`, then rollback. A confirmed runtime configuration error attempts immediate file restoration and a recovery reload under the same lock. Other runtime failures preserve the applying journal for explicit recovery. A broken SSH connection means unknown outcome, never successful rollback.

Rollback restores preimages and removes only files recorded as newly created. It verifies all preimage checksums before writing, rejects local drift, and restores successive current deployment heads; an arbitrary historical snapshot cannot skip newer heads. This protects both local edits and unrelated files. Existing exact destination files are adopted with a backup on first deployment; unrelated files in the same directory remain untouched. Directories are never taken over or removed. Source/destination symlinks are rejected rather than followed. File modes are preserved with group/world write removed on deployment. Runtime commands never run as root.

## State and recovery

`$XDG_STATE_HOME/hypr-framework` defaults to `~/.local/state/hypr-framework`; it must remain within HOME. `current.json` records the manifest and deployment ID. `backups/<ID>/` stores preimages, metadata, previous state, Git commit/dirty indicator, status and failure diagnostics. Per-deployment `events.jsonl` files record timestamped INFO/ERROR/SUCCESS milestones; successful metadata also records validation/reload messages and observed Hyprland version. `staging/<UUID>/` holds unvalidated transfers. Pre-apply validation errors are retained as staging `failure.json`; a failed rsync leaves its partial stage without applying live files. Staging prefixes can be configured beneath `staging/`. Successful backups are retained by target setting `RETAIN_BACKUPS` (minimum one); failed/restored diagnostics are retained for manual inspection. Retention may limit how far back head-by-head rollback can go. Abandoned stages are retained for diagnosis and may be manually removed after confirming there is no running deployment; no unattended pruning is performed.

The remote worker is supplied over authenticated SSH as Python source, with JSON request stdin; no target values are executed as shell code. rsync uses argument protection and only writes to a newly prepared stage. The project does not deploy itself as a daemon. The watcher is foreground-only and serializes deployments; remote flock also serializes independent hosts and rollback. inotify events plus content reconciliation cover directory-creation races and events arriving during SSH. Backoff grows from one to thirty seconds for transport failures while the shared SSH connection is active, or in noninteractive mode. If an interactive SSH master closes, the watcher exits with a restart instruction. Validation and runtime errors require a source change or manual recovery. SIGINT/SIGTERM clean up the monitor. An in-flight SSH process may finish remotely; inspect state before retrying.
