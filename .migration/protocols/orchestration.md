# Native Orca Run

## Rules

The director owns a single local Run. Check the recorded receipt with resume before any new launch. Use the installed Orca orchestration guide and the studio adapter. Orca owns live tasks, dependencies, dispatches and messages. Git records actual history and migration-project stores approved plans and evidence.

Treat the plan as a proposal until its dependencies and base SHA are accepted. Dispatch ready tasks into Orca-managed worktrees. Hold shared lockfiles, manifests, migrations and generated bindings under one writer. Count temporary specialists toward the configured worker limit.

When a receipt is uncertain, reconcile it with live Orca first. A missing worker, detached tree, mismatched SHA or absent result is a blocker. Review and revalidate before acceptance. See the orchestration guide for the available commands.

## Enforced by

- `runtime.py` journals every Orca mutation (`begin`/`settled`) and refuses new mutations while a receipt is unconfirmed; `migration.py resume` reconciles them.
- One Run per repository (objective marker from the Git common dir) and one director session (`bind`, `resume --adopt`).
- Covered by `test_runtime.py`.
