# Git and integration

## Rules

Pin the immutable source revision and agreed integration base. Start each worker in the assigned worktree. Keep unrelated host files, author changes, legacy history and repository instructions intact.

Use a local branch and review actual commits and changed paths. A changed dependency/base invalidates affected reviews. Rebuild and retest after conflict resolution, integration or generated binding changes.

Separate host application code, evidence and runtime state. Retain legacy paths until the owner approves retirement after rollback verification.

## Enforced by

- `runtime.dispatch_task` requires the contract's base SHA to equal HEAD; workers start in `new-child` Orca worktrees at that SHA.
- `record_gate` refuses evidence from a dirty tree or a stale SHA; the installer never overwrites host-owned files (`test_records.py`, `test_distribution.py`).
