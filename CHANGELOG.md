# Changelog

## 0.1.0 — unreleased

First pre-release of the studio.

- Preview-first installer and updater with managed-file hashes, bounded instruction blocks, an interruption journal,
  conflict refusal and path/symlink guards.
- Seven roles (director, analyst, rust, client, qa, release, redteam) with provider/model/effort configuration validated against
  the installed Codex and Claude Code catalogs, and local overrides in `.migration/local/`.
- Native Orca adapter: Run binding, task-graph registration, scoped dispatch with worker limits and write-scope
  overlap checks, independent acceptance, and `resume` reconciliation of lost receipts and workers.
- Nineteen first-party migration skills with inputs, procedure, constraints, completion and exclusions (structure
  enforced by a test); eleven workflows with roles, inputs, CLI steps and spec gates A–I (enforced by a test), eight protocols, two profiles and three pinned optional external skill packs
  (Markdown only, per-file SHA-256).
- Versioned schemas and records: discovery, baseline, parity matrix, evidence receipts, review identity and release gate.
- Red team (`redteam` role, `adversarial-security-testing` and `exploit-regression-tests` skills, `red-team` workflow
  and rules of engagement): attacks isolated instances, reports each exploit to the director, who has the owning role
  fix it; the release gate requires a red-team campaign at the integrated commit with no open critical/high finding.
- Evaluation suite: eleven deterministic offline cases (including a planted-vulnerability red-team case), an opt-in budgeted live comparison runner and a loopback pilot (API, Chromium SSR, wasm32 shared core, and PostgreSQL parity in a disposable container).
