# Changelog

## 0.1.0 — unreleased

First pre-release of the studio.

- Preview-first installer and updater with managed-file hashes, bounded instruction blocks, an interruption journal,
  conflict refusal and path/symlink guards.
- Six roles (director, analyst, rust, client, qa, release) with provider/model/effort configuration validated against
  the installed Codex and Claude Code catalogs, and local overrides in `.migration/local/`.
- Native Orca adapter: Run binding, task-graph registration, scoped dispatch with worker limits and write-scope
  overlap checks, independent acceptance, and `resume` reconciliation of lost receipts and workers.
- Nineteen first-party migration skills with inputs, procedure, constraints, completion and exclusions (structure
  enforced by a test); eleven workflows with roles, inputs, CLI steps and spec gates A–I (enforced by a test), eight protocols, two profiles and one pinned optional
  external skill pack.
- Versioned schemas and records: discovery, baseline, parity matrix, evidence receipts, review identity and release gate.
- Evaluation suite: ten deterministic offline cases, an opt-in budgeted live comparison runner and a loopback pilot.
