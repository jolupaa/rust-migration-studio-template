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
- Test suite: `python3 .migration/scripts/migration.py test` (46 tests, all pass at `2064dea`).
- Done by Claude: runtime test double fix; `migration.py` CLI (all spec commands); `runtime.resume` and
  `runtime.accept`; end-to-end CLI install/update test; `.gitignore` fix (the `target/` rule had excluded
  `.migration/profiles/target/`); the six record templates; first live pilot
  (`evals/results/pilot-2026-11-28.json`: Linux backend and Chromium SSR web passed; iOS/Android/WASM/PostgreSQL
  not run).
- Verified live: `validate --online` resolves real Codex models from `codex app-server model/list`; `eval --offline`
  accepts every reference case and rejects every regression.
- Pilot reproduction: `cargo build --locked` in `evals/fixtures/catalog/replacement`, then
  `python3 evals/runner/pilot.py --browser ~/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome`
  (playwright-core 1.65.1 wants chromium_headless_shell-1255, which is not downloaded on this host).

## Next steps

Tracked against `docs/IMPLEMENTATION.md` milestones and spec section 13 acceptance criteria.

1. README, CHANGELOG, `evals/README.md`, `.migration/integrations/orca/README.md` and
   `docs/{INSTALLATION,USAGE,CUSTOMIZATION,ORCHESTRATION,MIGRATION_GUIDE,VERIFICATION,SECURITY,UPDATING}.md`.
2. `.github/workflows/ci.yml` running the public commands offline.
3. Live Orca smoke test of the director path (`start --here`, `resume`) against the real runtime. Dispatching workers
   spends model usage, so ask the owner before running a live worker.
4. Release prep: verification report (`docs/VERIFICATION_REPORT.md`) and remaining limitations.
