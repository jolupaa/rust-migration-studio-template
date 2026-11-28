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
- Test suite: `python3 .migration/scripts/migration.py test` — 47 tests, all pass on Python 3.14 and 3.10.
- Done by Claude: runtime test double fix; `migration.py` CLI (all spec commands); `runtime.resume` and
  `runtime.accept`; end-to-end CLI install/update test; `.gitignore` fix (the `target/` rule had excluded
  `.migration/profiles/target/`); the six record templates; first live pilot
  (`evals/results/pilot-2026-11-28.json`); README, CHANGELOG, all eight docs guides, evals and Orca integration
  notes; `.github/workflows/ci.yml`; `docs/VERIFICATION_REPORT.md`. This file moved from `docs/` to the repo root
  because the installer ships `docs/**` to every host (a test now guards that).
- Verified live: `validate --online` resolves real Codex models; `eval --offline` passes 10/10; pilot passes for
  the Linux backend and Chromium SSR web.
- Pilot reproduction: `cargo build --locked` in `evals/fixtures/catalog/replacement`, then
  `python3 evals/runner/pilot.py --browser ~/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome`
  (playwright-core 1.65.1 wants chromium_headless_shell-1255, which is not downloaded on this host).

## Next steps

Each item below needs an owner decision or spends resources; ask before doing it.

1. **Live Orca smoke test** of `start --here` / `resume` against the real runtime in a throwaway fixture host, then
   one live worker dispatch (spends model usage). Spec acceptance criterion 3.
2. **Push the branch and run CI** on GitHub (`jolupaa/rust-migration-studio`), then open a PR to `main`.
3. **WASM and PostgreSQL** pilot coverage: `rustup target add wasm32-unknown-unknown`, install Trunk, add a CSR
   check and a database-backed fixture. iOS needs macOS/Xcode; Android needs SDK/NDK configuration.
4. **Clean up** the redundant `/tmp/ridge-*` worktrees (`git worktree remove`).
5. **Before publishing the template**: delete this `HANDOFF.md` (it holds local paths and session IDs).
