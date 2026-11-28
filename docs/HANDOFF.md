# Agent relay handoff

The owner runs this build as a relay between two agents in Orca:

- **Claude** (main agent): Orca chat `orca_session_id:e3ba402b-fd0e-4ae5-bd0e-19ed7fd11deb`, opened in
  `/home/jolupa/orca/projects/rust-migration`. Its ID may change; confirm with `orca agent list --json`.
- **Codex** ("Rust migration studio"): Orca chat `orca_session_id:27075309-4b8f-41a9-95d5-6d2ff4310b1e`, working in
  this worktree (`/home/jolupa/orca/workspaces/rust-migration/ridgehead`, branch `jolupaa/rust-migration-studio`).

## Relay rules

1. One writer at a time. The active agent owns this worktree; the other stays idle.
2. When the active agent is close to its usage limit, it commits work in progress, updates this file, and sends the
   other agent an Orca mail:
   `orca orchestration send --to orca_session_id:<other> --type handoff --subject "Rust Migration Studio relay" --body-file <file> --json`.
   The mail asks the other agent to continue from this file once its usage is available.
3. If an agent runs out of **weekly** usage, the agent whose usage resets sooner continues. Record known reset times
   below at every handoff. Codex's limits can be read from `~/.codex/sessions/**/*.jsonl` (`rate_limits` in
   `token_count` events: `primary` is the 5-hour window, `secondary` the weekly window, `resets_at` in epoch seconds).
4. The receiving agent reads this file and `git log`, runs the test suite, then continues with **Next steps**.

## Known usage resets

| Agent | Window | Resets (local time) | Recorded |
| --- | --- | --- | --- |
| Codex | weekly (18% used) | 2026-12-04 ~23:43 | 2026-11-28 13:40 by Claude, from Codex logs |
| Claude | weekly | unknown to the agent; the owner can check `/usage` | 2026-11-28 |

## Current state

Updated 2026-11-28 by Claude.

- Codex and three of its worker subagents built the foundation in parallel worktrees (`/tmp/ridge-orca-runtime`,
  `/tmp/ridge-records`, `/tmp/ridge-evals-2811`). Claude consolidated those into this worktree (commit `3a50b29`).
  The `/tmp` worktrees are now redundant copies and can be removed with `git worktree remove` once no longer needed.
- Test suite: `python3 -m unittest discover -s .migration/tests` — all tests pass as of the latest commit.
- Fixed: the runtime test double lacked `orca agent list`, so 5 runtime tests failed; added it, plus two negative tests
  for director identity.

## Next steps

Tracked against `docs/IMPLEMENTATION.md` milestones and spec section 13 acceptance criteria.

1. **`migration.py` CLI** (missing; referenced by `AGENTS.md`, `orca.yaml` and `distribution.release`). Wire install,
   update, doctor, setup, validate, start, status, resume, dispatch, test, eval and the records commands.
2. **`resume`** in `runtime.py`: reconcile the journal with live Orca Runs/tasks/workers, Git HEAD and evidence; never
   report a lost worker as complete.
3. Templates listed in the spec (task-contract.json, feature-spec.md, parity-matrix.json, verification-report.md,
   decision-record.md, release-checklist.md), `.migration/integrations/orca/`, README, CHANGELOG and
   `docs/{INSTALLATION,USAGE,CUSTOMIZATION,ORCHESTRATION,MIGRATION_GUIDE,VERIFICATION,SECURITY,UPDATING}.md`.
4. `.github/workflows/ci.yml` running the public commands.
5. Pilot (`evals/runner/pilot.py`, catalog fixture): build the Rust replacement, run legacy/new comparison, record
   exactly which platforms ran.
6. Release prep: clean-checkout install/upgrade test, verification report, limitations.
