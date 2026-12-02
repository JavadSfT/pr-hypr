---
name: arch-dependencies
description: Maintain official Pacman and opt-in AUR manifests, installation profiles and safe package plans.
---

# arch-dependencies

Use for the task described above within this framework. General repository rules remain in AGENTS.md.

## Preliminary checks and relevant files

Inspect packages/, scripts/framework.py install, docs/installation.md and compatibility.md. Verify exact names using the official Arch database or AUR; record unreachable sources as unverified.

## Workflow

Prefer official repositories, avoid duplicate/conflicting providers, keep applications/development optional. Package work is separate from sync. Full upgrades require the explicit documented flag and interactive Pacman confirmation. Only an explicitly selected existing yay/paru helper handles opted-in AUR builds after PKGBUILD review.

## Validation

make check test; ./install.sh --profile vm --dry-run and workstation --dry-run; do not install unless authorized.

## Failure modes and safety

Restricted networks, absent helper or package conflicts stop cleanly; never -Sy-only, root AUR builds, disabled signatures/TLS or remote scripts piped into shells.

## Completion criteria

Requested behavior is implemented, relevant isolated checks pass or skipped/failed checks are explained, documentation matches behavior, and live verification is explicitly distinguished from local tests. No unrequested system or remote changes are performed.
