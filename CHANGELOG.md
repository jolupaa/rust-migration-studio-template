# Changelog

## 0.1.0 — unreleased

First pre-release of the studio.

- Preview-first installer and updater with managed-file hashes, bounded instruction blocks, an interruption journal,
  conflict refusal and path/symlink guards. Accepts the documented `../existing-app` form; usage errors are JSON.
- Seven roles (director, analyst, rust, client, qa, release, redteam) with provider/model/effort configuration
  validated against the installed Codex and Claude Code catalogs, and local overrides in `.migration/local/`.
- Native Orca adapter: Run binding, task-graph registration, scoped dispatch with worker limits and write-scope
  overlap checks, and `resume` reconciliation of lost receipts and workers. One director per repository across linked
  worktrees, with its journal in the Git common directory and `resume --adopt` recovery when the owning worktree is
  lost.
- Independent acceptance: the reviewer must be a completed QA dispatch on a separate review contract whose Orca result
  carries the report checksum; parity reviews count only when they match that Orca-verified acceptance.
- Twenty-one first-party skills (inputs, procedure, constraints, completion, exclusions), twelve workflows (roles,
  inputs, CLI steps, spec gates A–I and R), nine protocols with an "Enforced by" section, two profiles and three
  pinned optional external skill packs (Markdown only, per-file SHA-256).
- Versioned schemas and records: discovery, baseline, parity matrix, evidence receipts (process-group cleanup on
  timeout), review identity and release gate. Duplicate JSON keys are refused.
- Red team (`redteam` role, `adversarial-security-testing` and `exploit-regression-tests` skills, `red-team` workflow
  and rules of engagement): attacks isolated instances and reports each exploit to the director, who has the owning
  role fix it. The release gate requires a red-team campaign at the integrated commit with no open critical/high
  finding and every resolved finding's exploit test present in that commit.
- Evaluation suite: eleven deterministic offline cases (including a planted-vulnerability red-team case), an opt-in
  budgeted live comparison runner, and a loopback pilot comparing API, Chromium SSR, a wasm32 shared core and
  PostgreSQL behavior through a proxy-free, non-redirecting, type-exact client.

- Live Orca smoke test: a real director bound a Run, registered the task graph and dispatched a QA worker that
  delivered within its scope. `resume` now lists worker reports left unread when Orca does not wake a chat director.
- Discovery resolves Express mounts (`app.use('/prefix', router)`, ES imports, CommonJS and inline `require`, nested
  routers) to real URLs, lists ordinary files as supporting code (`inventory/supporting.json`), and keeps as unknowns
  only behavior outside routes and screens (realtime, background work, server actions, navigation, process hooks),
  unmounted routers and non-literal paths.
- Real paths are resolved consistently, so hosts under symlinked directories (macOS `/var`, `/tmp`) work.

### Security

Studio red-team campaign RT-S1…RT-S10 (details in `docs/VERIFICATION_REPORT.md`): all ten findings fixed with exploit
regression tests, among them self-declared reviewer identities (RT-S1, RT-S7), a second director on one Run (RT-S4),
code hidden from discovery (RT-S6), hostile file names (RT-S8), forgeable owner approvals (RT-S9) and duplicate JSON
keys (RT-S10).

- Owner decisions must be committed in a commit signed with the owner's SSH key (`owner/allowed_signers`, changed
  only by already trusted keys); gates needing an owner decision fail closed without it (RT-S9).
