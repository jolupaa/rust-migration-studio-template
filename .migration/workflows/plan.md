# Plan the migration

## Roles

Director and analyst.

## Inputs

- Gates A and B passed; accepted specifications; the risk register; team limits.

## Steps

1. Analyst and director (`migration-planning`): choose the first thin vertical slice (for example authentication and
   one protected screen) that crosses every required platform.
2. Write implementation contracts in `migration-project/plan/tasks.json` from
   `.migration/templates/task-contract.json`: role, specialty and finish condition, authorized paths, references,
   skills, constraints, deliverables, acceptance criteria and machine-readable verification commands.
3. Keep parallel scopes disjoint; serialize shared manifests, `Cargo.lock`, migrations, contracts and bindings.
4. Run `python .migration/scripts/migration.py status` to validate the graph (no cycles, valid references) and fix every error.
5. Record milestones and risks; mark contracts needing owner authorization with `approval_required: true`.
6. Present the plan to the owner and record the decision in `migration-project/decisions/`.

## Gate

**Gate C (planning half):** the graph validates, required pairs are covered, and the owner accepted the plan. The foundation workflow completes Gate C.
