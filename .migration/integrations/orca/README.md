# Orca

The studio drives Orca only through its installed CLI (`orca`, or `ORCA_CLI_COMMAND` when Orca sets it), always with
`--environment local --json`. `.migration/scripts/runtime.py` is the only module that calls it.

| Studio action | Orca commands |
| --- | --- |
| Bind the director's Run | `orchestration run-list`, `run-create --objective <project marker>`, `run-show`, `run-current`, `run-use` |
| Confirm the director | `worktree current`, `agent list` (session and provider must match this workspace) |
| Register contracts | `orchestration task-list`, `task-create --task-title <contract id> --spec-file … --deps …` |
| Dispatch a worker | `orchestration worker-start --run … --task … --worktree new-child --base-branch <base SHA> --setup skip` |
| Reconcile | `orchestration task-list`, `worker-list` (paged), `agent list` |
| Validate roles | `agent installed`; models from `codex app-server model/list` or the Claude catalog |

The run marker is `Migration Studio <hash of the Git common dir>`, so one repository maps to exactly one Run. A pending
mutation is journaled in `rust-migration-studio/worktree.json` inside the Git common directory before the call and cleared only after a confirmed receipt or
a matching live object. A lost receipt makes the next call stop and ask for `resume`, never repeat the mutation.

Studio lifecycle states (`planned … integrated`) are recorded in `migration-project/`; they are not Orca task statuses.
Orca's task status (`ready`, `completed`, …) only tells the studio whether a native task exists and has finished.
Run creation, current Run lookup and dependent task registration were exercised on Orca 1.4.278. Worker launch and acceptance have automated adapter coverage. See the verification report for live execution scope.
