# Rust Migration Studio for Orca

A reusable multi-agent studio that migrates an existing application to a Rust-first stack. You open your repository in
Orca, describe the migration to one **Migration Director**, and the director coordinates specialist workers — including
a red team whose only job is to break the replacement — through
Orca's native Runs, tasks and worktrees, with evidence-backed parity tracking and independent review.

It is a migration framework, not a starter app and not a one-off port. The first supported source profile is React
Native/Expo + Express.js + Next.js. The default target is a shared Rust core, Axum, Leptos, SwiftUI and Jetpack
Compose (`.migration/profiles/`).

> **Status: 0.1.0, pre-release.** The installer, records, gates, runtime adapter and evaluations are tested; the pilot
> has run for the Linux backend, Chromium web, a wasm32 shared crate and PostgreSQL. See [Limitations](#limitations).

## Quick start

```bash
# From this template checkout: preview, then apply, an install into your existing repository.
python3 .migration/scripts/migration.py install ../existing-app
python3 .migration/scripts/migration.py install ../existing-app --apply

# In the host repository (commit the install first).
python3 .migration/scripts/migration.py setup --skip-downloads
python3 .migration/scripts/migration.py doctor --scope backend --scope web-ssr
python3 .migration/scripts/migration.py validate --online
python3 .migration/scripts/migration.py start
```

Then describe the migration to the director in Orca. Every command prints JSON and exits nonzero on failure.

## Commands

| Command | Purpose |
| --- | --- |
| `install <host>` / `update <host>` `[--apply]` | Preview, then apply, a release from this checkout. Conflicts block the whole change. |
| `doctor [--scope …]` | Report tools per scope (`studio`, `legacy`, `backend`, `database`, `web-csr`, `web-ssr`, `browser-e2e`, `ios`, `android`). |
| `setup [--skip-downloads]` | Seed missing `migration-project/` records; never downloads implicitly. |
| `validate [--online]` | Check configuration, skills and records; `--online` checks models and efforts against the real clients. |
| `start [--here]` | Launch or attach the director and bind its Orca Run. |
| `status` | Regenerate `migration-project/status.md` from validated records. |
| `resume [--adopt]` | Reconcile the journal with live Orca, Git and evidence without starting work. |
| `discover`, `baseline`, `plan` | Inventory committed source, freeze the baseline, propose the task graph. |
| `dispatch <task>` / `accept <task> <report>` | Start one scoped worker; record an independent acceptance. |
| `evidence …`, `release-gate` | Capture a sanitized check receipt; check integrated parity and readiness. |
| `pack <id> [--apply]` | Preview or install a pinned optional external skill pack. |
| `doctor --scope security` | Check red-team tooling (cargo-audit, cargo-deny; optional cargo-fuzz, semgrep, ZAP). |
| `test`, `eval --offline` | Run the studio's own tests and the offline evaluation suite. |

## Layout

```text
.migration/   team.yaml, settings.yaml, agents/, protocols/, workflows/, skills/ (21), profiles/, schemas/,
              templates/, integrations/, scripts/migration.py, tests/
evals/        cases/, fixtures/, runner/, results/
docs/         installation, usage, customization, orchestration, migration guide, verification, security, updating
```

Installed hosts also get `.agents/skills/` (Codex) and `.claude/skills/` (Claude Code) copies generated from the one
canonical skill source, and bounded blocks in `AGENTS.md`, `CLAUDE.md` and `.gitignore`.

## Limitations

- Verified on Linux x86_64 only. The pilot ran the Linux Axum backend, Chromium SSR web, a wasm32 shared-core check
  and PostgreSQL parity for one CRUD slice; iOS, Android and a WASM CSR app have not run
  (`evals/results/pilot-2026-11-28-postgres.json`).
- The Orca adapter is tested against a recorded double of Orca 1.4.278. A live worker dispatch has not been exercised
  end to end, because it spends model usage and needs owner approval.
- Live model evaluations (`eval --live`) are implemented but have not been run; no benchmark results are claimed.
- Three optional external packs are pinned (`rewrite-typescript`, `superpowers-quality`, `swiftui-pro`); the other
  candidates were reviewed and are documented with reasons in `.migration/integrations/skill-packs/README.md`.

Documentation: [Installation](docs/INSTALLATION.md) · [Usage](docs/USAGE.md) · [Customization](docs/CUSTOMIZATION.md) ·
[Orchestration](docs/ORCHESTRATION.md) · [Migration guide](docs/MIGRATION_GUIDE.md) ·
[Verification](docs/VERIFICATION.md) · [Security](docs/SECURITY.md) · [Updating](docs/UPDATING.md)

License: MIT (see `LICENSE`).
