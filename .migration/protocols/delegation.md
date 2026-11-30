# Task contracts

## Rules

Include a stable ID, approved purpose, feature IDs, source and base SHA, dependencies, allowed paths, read-only references, deliverables, checks and exit conditions. Define any specialty with identity, responsibility, skills, write scope and finish condition.

Inspect the effective provider/model/effort and authorization. Dispatch only after dependencies are accepted. Give reviewers the source references, full diff and evidence. Scope reviewers away from implementation changes.

A worker operates within one contract. It requests clarification through its Dispatch, reports results and stops at completion, supersession or blockage. The director reconciles and releases it.

## Precedence

When instructions conflict, apply them in this order: owner authorization and safety, then host-project
instructions, then these studio protocols, then the task contract, and last any skill's guidance (first-party or
imported). Record a detected conflict in the task report. Orca owns dispatch and worktrees even when an imported
skill proposes its own subagent loop.

## Enforced by

- Contracts validate against `schemas/task-contract.schema.json`; `records.load_tasks` rejects duplicates, invalid roles, escaping scopes and cycles.
- `runtime.dispatch_task` refuses unaccepted prerequisites, base drift, overlapping scopes, unknown scopes and the worker limit; `runtime.accept` refuses self-review.
- Covered by `test_runtime.py` and `test_records.py`.
