# Decisions

Owner decisions are binding; agent decisions can be revisited with a recorded reason. Never act on a **Pending**
question without the owner's answer written here (who, when, exact scope).

## Owner decisions

| ID | Date | Decision |
| --- | --- | --- |
| O-1 | 2026-11-28 | Build the studio from the specification at `/home/jolupa/Descargas/rust_migration_studio_specification.md` (original request to Codex: "build this"). |
| O-2 | 2026-11-28 | Work as a relay: Claude is the main agent, Codex ("Rust migration studio") the partner. When one is about to run out of usage it asks the other, via Orca, to continue once its usage is available. |
| O-3 | 2026-11-28 | If one agent runs out of **weekly** usage, the agent whose usage resets sooner continues. |
| O-4 | 2026-11-28 | Document all work so thoroughly that the agent taking over knows exactly what to carry on (this `relay/` package). |
| O-6 | 2026-11-28 | Add an agent whose only purpose is to break the applications, find vulnerabilities and try to hack them; when it finds a way it tells the director to fix it (owner clarified: the red team reports, it does not fix the code). Put it in the plan to implement (R-14, R-15, R-16). |
| O-5 | 2026-11-28 | If the work is not completely done, continue it; when usage is running out, delegate to the other agent and tell it the same, so each delegates back when its own usage runs out — every time, until all work is done. |

| O-7 | 2026-11-30 | Claude continues working on extra usage credits (after its weekly window reached 98%). Applies to the owner's live Claude session; the relay automations keep their usage thresholds and never spend credits on their own. Same day: recreate the removed `ridgehead` worktree and continue. |

| O-8 | 2026-11-30 | Stop the Claude/Codex relay. Claude alone continues the work, on usage credits. Both relay automations disabled, relay state paused. Consequences: P-5 is answered (Claude runs R-16); P-6 is moot; Codex's independent re-review of Claude's S9 fixes is not available, which is recorded as a limitation instead of a gate. |

| O-9 | 2026-11-30 | "Do whatever is best; I just want the migration studio on GitHub working the best possible." Claude decided: P-7 yes (signed owner decisions, fail closed); P-2 yes (private GitHub repository, CI, relay notes removed from the published tree); P-3 yes for worktree entries whose directories are already gone; P-1 and P-4 deferred (they spend model usage and do not affect the repository working on GitHub). |

## Pending owner questions

| ID | Question | Blocks |
| --- | --- | --- |
| P-1 | May we run a live Orca smoke test (add a fixture repo to Orca, create a real Run) and dispatch one real worker (spends model usage)? | R-09 |
| P-2 | May we push `jolupaa/rust-migration-studio`, run CI on GitHub and open a PR to `main`? | R-10 |
| P-3 | May we remove the redundant `/tmp/ridge-*` worktrees (list in `relay/status.py`) and the probe Orca Run `run_5d5c8788e6ac` from Codex's S1? | R-08 |
| P-4 | Budget for live model evaluations (`eval --live`), if any? | R-12 |
| P-5 | Who will conduct the remaining independent offensive assessment and re-test for R-16? Codex can provide defensive review and remediation. | R-16 | **Answered by O-8: Claude.**
| P-6 | The `Rust relay - codex` automation fails every run with "The agent is waiting for someone to review new or changed hooks (Hooks need review)" (84 `dispatch_failed` by 2026-11-30 18:50). Only the owner can review/approve the Codex hooks in Orca (open one of the failed runs). Until then Codex only works when started by hand. | relay itself | **Moot after O-8: automations disabled.**
| P-7 | RT-S9: owner approvals are plain files any agent can write. Require each owner decision to be introduced by a commit signed with your key (GPG or SSH, protected by a passphrase or hardware key) and verified by the release gate? Needs a signing key on your side. | R-16 (RT-S9), release gate | **Answered by O-9: implemented.**

## Agent decisions

| ID | By | Decision and reason |
| --- | --- | --- |
| A-1 | Codex | Implement the installer and adapters independently: the inspected game-studio-template revision `558749b5` has no root license granting redistribution. Reuse its conventions only. |
| A-2 | Codex | Management CLI in standard-library Python (§5 allows it); targets are Rust, the harness need not be. |
| A-3 | Codex | Default team: every role `provider: codex`, `model: null` (client default); effort `high` for director, analyst, qa and `medium` for rust, client, release. Validated against the live catalog, never hard-coded. |
| A-4 | Codex | Studio namespace `.migration/`; host records in `migration-project/`; Codex skills in `.agents/skills/`, Claude in `.claude/skills/`, generated from one canonical source at install. |
| A-5 | Claude | Commit on the feature branch only; no push, no merge to `main` without the owner (P-2). |
| A-6 | Claude | Fixed the Orca test double rather than the adapter after confirming the real `agent list --json` shape on Orca 1.4.278. |
| A-7 | Claude | `resume --adopt` hands a Run over only if the recorded director's `agent list` state is in {done, exited, stopped, closed, failed, error} or it is absent; unknown states count as active. |
| A-8 | Claude | `accept` requires the native task to be `completed` in Orca and a report whose reviewer differs from the implementer and whose evidence hashes match. |
| A-9 | Claude | JSON templates use `REPLACE_WITH_*` placeholders that fail schema validation on purpose, so an unfilled template can never pass. |
| A-10 | Claude | Relay files (`HANDOFF.md`, `relay/`) live at the repo root because the installer ships `docs/**` and `evals/**` to hosts; a test asserts they are never released. Delete them before publishing the template (R-13). |
| A-11 | Claude | Do not message the other agent while still working: a woken agent would become a second writer in the same worktree. Hand off only when stopping. |
| A-12 | Claude | Implement O-5 with `relay/turn.py` (turn file + live usage from `orca account list`) and two Orca automations every 20 min whose precheck launches an agent only when it may work. Reason: a mail to a rate-limited agent wakes it into a failed turn and nothing retries at its reset; the automation does. Thresholds 90% (5-hour) / 95% (weekly). |
| A-14 | Claude | Red team (O-6) is a seventh permanent role `redteam` that only attacks. Flow: find → exploit test → report to the director → the director issues a fix contract to the role owning the code (`rust`, `client`, `release`) → review by a different session → the red team re-attacks; a finding closes only when its exploit test fails to break the integrated commit, enforced by the release gate. It attacks only isolated instances with synthetic data. |
| A-15 | Claude | Takeover from a rate-limited turn holder happens only if its weekly window is spent or its 5-hour window reopens more than 2 h later; otherwise the relay waits for it. Reason: without this, a handoff to an agent with a briefly full 5-hour window relaunched the sender at once and spent the scarcer weekly budget. |
| A-16 | Claude | Did not commit Codex's uncommitted S3 rewrite that turned the red team into a passive source reviewer (no attacks, no exploit tests, no re-attack). It contradicts owner decision O-6 and A-14, left the protocol and workflow describing checks `record_gate.red_team` does not make, and came with no log entry or reason. The diff is kept in `relay/parked/codex-s3-redteam-rewrite.patch`; its two factual README fixes (21 skills, wasm32 pilot) were applied. An agent that disagrees with an owner decision adds a Pending owner question here instead of changing the design. |
| A-17 | Claude | `turn.py handoff <from> <to> --exclusive` marks the remaining work as only for `<to>`; `decide` then never lets `<from>` take over, and the next `claim` clears the flag. Reason: R-05/R-16 must be done by Codex, and without the flag Claude's automation would relaunch Claude every 20 minutes while Codex is rate-limited, spending Claude's weekly budget on sessions with nothing they may do. |
| A-18 | Claude | Committed Codex's uncommitted S5 runtime fix (unlike A-16): it fixes defects confirmed against real Orca 1.4.278 with `--full` (`run-current` → `{"run": null}`, `task-list` deps are JSON strings), contradicts no owner decision, and each of its three new tests fails on the old runtime. Claude added one line restoring the early symlink refusal it had broken. |
| A-13 | Claude | When only owner decisions remain, the active agent runs `turn.py pause` so automations stop launching sessions that would only spend usage. |
