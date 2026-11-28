# Start here — agent relay handoff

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

1. **One writer at a time.** The active agent owns the worktree; the other stays idle. Never message the other agent
   while you are still working — that would wake a second writer.
2. **Document as you go, not only at the end.** Every commit that completes or advances a task also updates
   `relay/TASKS.md` (status) and, at least once per session, `relay/LOG.md`. The next agent must be able to continue
   from the files alone, with no chat history.
3. **Hand off before you run out.** When your usage is close to its limit, run the handoff checklist below.
4. **Weekly limits.** If either agent has exhausted its weekly usage, the agent whose usage resets **sooner**
   continues. Record every reset time you know in the table below at each handoff.

## 4. Handoff checklist (outgoing agent)

1. Finish or cleanly park the current step: the suite must pass (`python3 .migration/scripts/migration.py test`), or
   the failing test and its cause are written in `relay/LOG.md` under **Left half-done**.
2. Update `relay/TASKS.md` statuses, append/complete your `relay/LOG.md` entry (template at the top of that file),
   update the reset table below.
3. Commit everything: `git add -A && git commit` (never leave work uncommitted; `/tmp` is wiped on reboot).
4. Copy `relay/handoff-message.md` to a scratch file, fill in the last line (SHA, tests, task), and send it:

   ```bash
   /home/jolupa/.config/orca/linux-orca-cli-shim/orca orchestration send \
     --to orca_session_id:<other agent> --type handoff \
     --subject "Rust Migration Studio relay" --body-file <filled copy> --json
   ```

5. Tell the owner, in your final reply, that you handed off and to whom.

If you stop without warning (usage cut off mid-turn), the owner tells the other agent: "read HANDOFF.md and continue".
Because of rule 2, the files are already current.

## 5. Known usage resets

| Agent | Window | Resets (local time) | Recorded by / source |
| --- | --- | --- | --- |
| Codex | weekly — 18% used | 2026-12-04 ~23:43 | Claude, 2026-11-28 13:40, from `~/.codex/sessions` (`relay/status.py` prints live values) |
| Codex | 5-hour | rolls every 5 h; last record already reset | same |
| Claude | 5-hour and weekly | not readable by the agent; the owner can check `/usage` | — |

## 6. Snapshot (keep this short; details live in relay/)

- **Latest state:** see `python3 relay/status.py`. At the time of writing, 48 tests pass on Python 3.14 and 3.10; the
  CLI, installer, records, Orca adapter (double-tested), offline evals and a live loopback pilot work.
- **Biggest gap:** the 11 workflows, role profiles and protocols are stubs (R-02, R-03). Skills are done (R-01).
- **Needs the owner:** live Orca test (P-1), push/CI/PR (P-2), `/tmp` worktree cleanup (P-3), live-eval budget (P-4).
- **Before publishing the template:** delete `HANDOFF.md` and `relay/` (they contain local paths and session IDs).
