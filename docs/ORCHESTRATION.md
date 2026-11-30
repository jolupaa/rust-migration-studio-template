# Orchestration

Orca is the source of truth for live Runs, tasks, dependencies, workers and messages; Git for code history;
`migration-project/` for approved specifications and evidence. The studio keeps no competing scheduler.

- One director per repository, bound to one Orca Run identified by a hash of the Git common directory.
- Each contract becomes one native Orca task, titled with the contract ID, with its dependencies as task deps.
  A contract that changes after registration is refused; issue a new contract ID instead.
- `dispatch` starts a worker only when: the native task is `ready`; every prerequisite is completed in Orca **and**
  independently accepted with unchanged evidence; HEAD descends from the approved base with identical application content; the contract needs no owner approval;
  the active worker count is below `max_workers`; and its paths overlap no active worker's scope.
- Lost, unverifiable or unmanaged workers count against capacity and block overlapping scopes.
- The adapter journals new Run, director, task and worker creation before calling Orca. An unconfirmed receipt stops further mutations until `resume` matches it
  against live Orca state.
- `resume --adopt` hands a Run to a new director session only when the recorded session is no longer active.

### Recover a removed director worktree

The Git common directory keeps the director lock, owning worktree path and runtime journal across linked-worktree removal. Open the same installed project and integration branch in a new local Orca director session, restore its committed project records and evidence, then run `python3 .migration/scripts/migration.py resume --adopt`. Recovery requires the original path to be gone and the previous director session to be inactive. Review pending receipts, base drift and missing evidence before dispatching. A Run that still has an unconfirmed creation receipt needs its original worktree.

On older installations, run `resume` in the original worktree after upgrading and before removing it. The first journal write migrates its local `.migration/state/runtime.json` under the repository lock. If the old worktree was already lost, restore its local journal and original path from backup. A missing legacy journal needs manual reconciliation with the owner.

Waking the director: when a worker finishes, its `worker_done` report goes to the Run's coordinator mailbox. In the live
smoke test on Orca 1.4.278 that did not wake an idle **chat** director; mail sent to the director's session did. If the
director stays idle after a worker finishes, write *continue* in its chat. `migration.py resume` lists unread worker
reports under `worker_reports_waiting`.

Lifecycle: `planned → ready → dispatched → implemented → verifying → verified → integrated`, plus `blocked`,
`changes_requested`, `cancelled` and `failed`. These are studio states, not Orca task statuses.
Red-team campaigns (`.migration/workflows/red-team.md`) run as `redteam` contracts scoped to test paths; findings
come back to the director, who issues fix contracts to the owning role.
See `.migration/integrations/orca/README.md` for the exact commands used.


## Accept a completed delivery

Give the QA reviewer a separate contract with `"review_of": "IMPLEMENT-01"`, name that task in its dependencies and assign a specific JSON report under `migration-project/reports/`. A review may start once its subject has completed in Orca. Other dependencies still need acceptance. Commit the scope and read-only references so the worker can see them in its new worktree. Record-only commits may advance HEAD while preserving the approved application tree.

The reviewer inspects the actual diff, evidence, exit codes and specification at the integrated revision. For an accepted delivery, write a report with this shape. Substitute real dispatch IDs, commit IDs and file digests.

```json
{
  "task_id": "IMPLEMENT-01",
  "review_task": "QA-01",
  "source_commit": "<source SHA>",
  "integrated_commit": "<integrated code SHA>",
  "result": "accepted",
  "implementer": "<implementation Dispatch ID>",
  "reviewer": "<QA Dispatch ID>",
  "checks": [
    {"artifact": "migration-project/reports/check.json", "exit_code": 0, "sha256": "<artifact SHA-256>"}
  ]
}
```

Return a line of the form `review-sha256 <64 lowercase hex digits>` in the successful QA worker result. Calculate the digest from the exact report file bytes. The director brings the unchanged report and evidence into its checkout and runs `migration.py accept IMPLEMENT-01 migration-project/reports/QA-01.json`. Reports from earlier builds without a completed reviewer dispatch need a fresh review. This native task handoff and the feature/platform parity review are separate records.
