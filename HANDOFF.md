# Start here — agent relay handoff

> **2026-11-30 — relay stopped (owner decision O-8).** Claude works alone on usage credits. Both Orca automations
> are disabled and `relay/STATE.json` is paused. The relay sections below are kept for history; do not restart the
> relay unless the owner asks. The task board, log and decisions remain the source of truth.

You are taking over the build of **Rust Migration Studio** (a reusable multi-agent Rust migration framework for
Orca) from another agent. This file tells you how the relay works and what to read, in order. Do not start coding
before step 3.

## 1. Orient (5 minutes)

```bash
cd /home/jolupa/orca/workspaces/rust-migration/ridgehead
python3 relay/status.py          # Git state, open tasks, test results, agent states, Codex usage windows
```

Then read, in this order:

1. `relay/TASKS.md` — **what to do next**: prioritized task board with steps and "done when" criteria, plus the
   spec-coverage tables. Take the top task whose status is `Ready`.
2. `relay/LOG.md` — the last entry says exactly where the previous agent stopped and anything left half-done.
3. `relay/DECISIONS.md` — owner decisions (binding), pending owner questions (do not act on them unanswered),
   and agent decisions with their reasons.
4. `relay/CODEMAP.md` — module map, flows, tests and traps.
5. The spec, `/home/jolupa/Descargas/rust_migration_studio_specification.md`, only the sections your task cites.

## 2. Who is who

| Agent | Orca address | Where it runs |
| --- | --- | --- |
| Claude (main agent) | `orca_session_id:e3ba402b-fd0e-4ae5-bd0e-19ed7fd11deb` | chat in `/home/jolupa/orca/projects/rust-migration` |
| Codex ("Rust migration studio") | `orca_session_id:27075309-4b8f-41a9-95d5-6d2ff4310b1e` | chat in this worktree |

IDs can change after a restart: confirm with `/home/jolupa/.config/orca/linux-orca-cli-shim/orca agent list --json`
(never run bare `orca` on Linux outside Orca terminals). Both agents work in **this** worktree, on branch
`jolupaa/rust-migration-studio`. Do not push or merge to `main` without the owner (see `relay/DECISIONS.md` P-2).

## 3. Relay rules (from the owner)

1. **Keep going until all the work is done.** The relay repeats — Claude → Codex → Claude → … — until every task in
   `relay/TASKS.md` is Done or needs an owner decision. Each agent gives the next one exactly these instructions.
2. **One writer at a time.** The agent holding the turn (`relay/STATE.json`) owns the worktree; the other stays idle.
   Never message the other agent while you are still working — that would wake a second writer.
3. **Document as you go, not only at the end.** Every commit that completes or advances a task also updates
   `relay/TASKS.md` (status) and, at least once per session, `relay/LOG.md`. The next agent must be able to continue
   from the files alone, with no chat history.
4. **Hand off before you run out.** After every commit run `python3 relay/turn.py should-handoff <you>`. When it
   prints `HAND OFF NOW` (5-hour window ≥ 90% or weekly ≥ 95%), run the handoff checklist below.
5. **Weekly limits.** If the agent holding the turn has no usage, the other agent takes over as soon as it has some —
   unless the holder's weekly window is unspent and its 5-hour window reopens within two hours, in which case the relay
   waits for it (no point spending the other agent's usage for a short gap). When both are out, whichever resets sooner
   resumes first. `relay/turn.py` and the automations enforce this.

## 4. How the relay runs itself

- **Usage** for both agents comes from Orca: `orca account list --json` → `result.rateLimits.{claude,codex}`
  (`session` = 5-hour window, `weekly`, each with `usedPercent` and `resetsAt` in ms). `python3 relay/turn.py status`
  prints it with whose turn it is and who may launch now.
- **Turn state** lives in `relay/STATE.json` (`turn`, `status`: `working` | `waiting` | `paused` | `done`).
  Commands: `claim <you>` at the start of a session, `handoff <you> <other>` at the end, `pause "<reason>"` when only
  owner decisions remain, `resume` after the owner answers, `done` when nothing is left.
- **Two Orca automations** run every 20 minutes in this worktree: `Rust relay - codex` (id
  `1c27d0b6-3027-4dc6-8bda-19de051b7585`) and `Rust relay - claude` (id `6409ff19-449e-432b-8011-f6ef6a27afe1`).
  Each first runs the precheck `python3 relay/turn.py precheck <agent>` (no model usage). It launches a fresh agent
  session only if the relay is not paused/done, no relay agent is working, and it is that agent's turn with usage
  available — or the turn holder has no usage and this agent does. The launched session's prompt says: claim, read
  this file, continue the top Ready task, document, hand off at the threshold.
- So a handoff to an agent that is rate-limited needs no timing: its automation starts it after its reset. An agent cut
  off mid-turn is resumed the same way, because rule 3 keeps the files current.
- Owner controls: `orca automations list --json`; stop the relay with `python3 relay/turn.py pause "owner stop"` or
  `orca automations remove <id>`.

## 5. Handoff checklist (outgoing agent)

1. Finish or cleanly park the current step: the suite must pass (`python3 .migration/scripts/migration.py test`), or
   the failing test and its cause are written in `relay/LOG.md` under **Left half-done**.
2. Update `relay/TASKS.md` statuses and complete your `relay/LOG.md` entry (template at the top of that file).
3. Run `python3 relay/turn.py handoff <you> <other>`, then commit everything (`git add -A && git commit`). Never leave
   work uncommitted; `/tmp` is wiped on reboot. Add `--exclusive` when every remaining Ready task must be done by the
   other agent (for example reviewing or attacking your code): otherwise, while the other agent is rate-limited, your
   own automation relaunches you every 20 minutes into a session with nothing you may do.
4. If the other agent has usage now (`turn.py status`), also mail its chat so it starts at once: copy
   `relay/handoff-message.md`, fill in the last line, and send it with
   `/home/jolupa/.config/orca/linux-orca-cli-shim/orca orchestration send --to orca_session_id:<other chat>
   --type handoff --subject "Rust Migration Studio relay" --body-file <filled copy> --json`.
   If it has no usage, skip the mail — a mail to a rate-limited agent only produces a failed turn; its automation
   will start it after the reset.
5. Tell the owner, in your final reply, that you handed off and to whom.

## 5b. Usage at the last check

| Agent | 5-hour window | Weekly | Checked |
| --- | --- | --- | --- |
| Claude | 10%, resets Sun 29 Nov 01:30 | 94%, resets Thu 03 Dec 09:00 | 2026-11-28 ~20:55 via `turn.py status` |
| Codex | 100%, resets Sun 29 Nov 01:35 | 70%, resets Fri 04 Dec 23:43 | same |

## 6. Snapshot (keep this short; details live in relay/)

- **Latest state:** see `python3 relay/status.py`. At the time of writing, 65 studio tests and 10 relay tests pass; the
  CLI, installer, records, Orca adapter (double-tested), offline evals and a live loopback pilot (API, Chromium SSR,
  wasm32 core, PostgreSQL) work.
- **Next work (Codex only):** R-16 (red-team Claude's code: Codex's S5 fixes RT-S2…RT-S5 are committed after Claude's
  review, campaign report still to write) and R-05 (review Claude's code, plus F-4 on S5's worktree ownership). Claude
  handed off with `--exclusive` so Claude's automation does not take over. Codex's S3 rewrite of the red-team role was parked, not committed (A-16):
  the red-team design is owner decision O-6; raise a Pending owner question instead of changing it.
- **Needs the owner:** live Orca test (P-1), push/CI/PR (P-2), `/tmp` worktree cleanup (P-3), live-eval budget (P-4).
- **Before publishing the template:** delete `HANDOFF.md` and `relay/` (they contain local paths and session IDs).
