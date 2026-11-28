---
name: migration-planning
description: Build the migration plan: milestones, an acyclic task graph of scoped contracts, write scopes, risks and gates, starting with a thin vertical slice. Use when the baseline is frozen and work must be scheduled; not for executing tasks or reviewing results.
---

# Migration planning

## Required inputs

- Frozen baseline (`migration-project/baseline.json`) with the source SHA and required feature/platform pairs.
- Reviewed feature specifications and the risk register.
- Team limits from `.migration/settings.yaml` and the target profile.

## Procedure

1. Run `python .migration/scripts/migration.py plan`. It proposes characterization (`BASE-*`) and review
   (`REVIEW-*`) contracts per feature in `migration-project/plan/tasks.json`.
2. Choose the first vertical slice (for example login plus one protected screen) that crosses every required
   platform, so Axum, Leptos, UniFFI, native builds, data and tests are proven together early.
3. Add implementation contracts from `.migration/templates/task-contract.json`: one role, an optional temporary
   specialty with a finish condition, `authorized_paths`, read-only references, skills, constraints, deliverables,
   acceptance criteria and machine-readable `verification` commands.
4. Keep write scopes disjoint for work that can run in parallel. Give shared manifests, `Cargo.lock`, migrations,
   contracts and generated bindings to a single serial task.
5. Express ordering only through `dependencies`. Check that the graph is acyclic (`migration.py status` validates).
6. Pin every contract's `base_commit` to the current integration SHA. Contracts needing owner authorization set
   `approval_required: true`.
7. Record milestones in `plan/milestones.md` and risks with owner, mitigation and closing evidence in `plan/risks.md`.
8. Present the plan to the owner as a proposal; dispatch nothing until it is accepted.

## Constraints

- No speculative abstractions; plan only what the discovered application needs.
- Do not change a registered contract — issue a new contract ID instead.
- Count temporary specialists toward the worker limit.
- Unavailable platforms appear as `blocked` work, never silently omitted.

## Completion

The graph validates, every required pair is covered by at least one contract, scopes do not overlap for parallel
tasks, and the owner has accepted the plan (input to Gate C).

## Does not apply

- Dispatching or integrating: the director uses `migration.py dispatch` and the `integrate` workflow.
- Cutover and rollback design: use `staged-cutover-and-rollback`.
