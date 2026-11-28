# Orchestration

Orca is the source of truth for live Runs, tasks, dependencies, workers and messages; Git for code history;
`migration-project/` for approved specifications and evidence. The studio keeps no competing scheduler.

- One director per repository, bound to one Orca Run identified by a hash of the Git common directory.
- Each contract becomes one native Orca task, titled with the contract ID, with its dependencies as task deps.
  A contract that changes after registration is refused; issue a new contract ID instead.
- `dispatch` starts a worker only when: the native task is `ready`; every prerequisite is completed in Orca **and**
  independently accepted with unchanged evidence; the base SHA equals HEAD; the contract needs no owner approval;
  the active worker count is below `max_workers`; and its paths overlap no active worker's scope.
- Lost, unverifiable or unmanaged workers count against capacity and block overlapping scopes.
- Every Orca mutation is journaled first. An unconfirmed receipt stops further mutations until `resume` matches it
  against live Orca state.
- `resume --adopt` hands a Run to a new director session only when the recorded session is no longer active.

Lifecycle: `planned → ready → dispatched → implemented → verifying → verified → integrated`, plus `blocked`,
`changes_requested`, `cancelled` and `failed`. These are studio states, not Orca task statuses.
Red-team campaigns (`.migration/workflows/red-team.md`) run as `redteam` contracts scoped to test paths; findings
come back to the director, who issues fix contracts to the owning role.
See `.migration/integrations/orca/README.md` for the exact commands used.
