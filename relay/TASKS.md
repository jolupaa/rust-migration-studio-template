# Task board

The single source of truth for what is left. Work top-down through **Ready** tasks; never start a task marked
**Needs owner** without the owner's recorded answer in `relay/DECISIONS.md`. When you finish a task: set its status
to `Done (<commit>)`, move it to the Done list, add a `relay/LOG.md` entry, and commit all three in the same commit.

Keep working through Ready tasks until none is left; then `python3 relay/turn.py pause "waiting for owner decisions"`.

Statuses: `Ready` (do it now, no approval needed) · `In progress (<agent>)` · `Needs owner` · `Blocked (<why>)` ·
`Done (<commit>)`. `python3 relay/status.py` lists every task that is not Done.

Spec = `/home/jolupa/Descargas/rust_migration_studio_specification.md` (sections cited as §n).

---

## Open tasks, in priority order

### R-01 · Deepen the 19 first-party skills to the spec's structure
**Status:** Done (see `git log --grep R-01`) — all 19 skills rewritten; `test_skills_follow_the_specification_structure` passes
**Why:** every `.migration/skills/*/SKILL.md` is a ~100-word paragraph stub with no sections (measured 2026-11-28:
96–130 words, zero `##` headings). §8 requires concise but complete skills: a trigger description, required inputs,
procedure, constraints, completion criteria, and an explicit statement of when the skill does not apply. The spec's
`express-to-axum` example (§8, "Example first-party skill") is the reference shape.
**Files:** `.migration/skills/<id>/SKILL.md` (19 files), `.migration/tests/test_catalog.py`, optionally
`.migration/skills/<id>/references/*.md` for long tables (progressive disclosure).
**Steps:**
1. Add a failing test first in `test_catalog.py`: each SKILL.md has frontmatter `name` == directory and a one-line
   `description` that says when to use it **and** when not to (contains "Use" and "Not for"/"not for"), plus the
   headings `## Required inputs`, `## Procedure`, `## Constraints`, `## Completion`, `## Does not apply`.
   Keep the frontmatter regex in `catalog.validate` working (single-line description).
2. Rewrite each skill from its spec row (§8 table) plus the matching workflow (§7 A–I) and tool table (§9).
   Cross-reference instead of duplicating: e.g. `express-to-axum` points to `api-contract-preservation` and
   `database-compatibility`; shared rules stay in `.migration/protocols/`. Name concrete checks from §7/§9
   (status codes, null vs omitted, cookies, pagination, `cargo check --target wasm32-unknown-unknown`, UniFFI
   binding smoke tests, Playwright toleranced screenshots, Maestro/XCTest/Compose UI tests …).
3. Keep each skill under ~600 words; move mapping tables to `references/`.
4. Run `python3 .migration/scripts/migration.py test` and `validate`; the end-to-end CLI test confirms the
   `.agents/` and `.claude/` copies still match the canonical files after install.
**Done when:** the new structure test passes for all 19 skills, the full suite passes, and `validate` passes.

### R-02 · Deepen the 11 workflows with steps, CLI commands and gates
**Status:** Done (see `git log --grep R-02`) — 11 workflows with Roles/Inputs/Steps/Gate, CLI commands and §7 gate letters; `test_workflows.py` passes
**Why:** `.migration/workflows/*.md` are ~50-word stubs. §7 defines Workflows A–I with numbered steps and Gates A–I.
**Files:** `.migration/workflows/*.md`; add a structure test (e.g. in `test_templates.py` or a new
`test_workflows.py`) requiring `## Inputs`, `## Steps`, `## Gate` and at least one `migration.py` command.
**Steps:** map each file to §7 (discover+baseline → A, characterization in baseline → B, plan+foundation → C,
migrate-backend → D, migrate-feature → shared core/E, migrate-web → F, migrate-mobile → G, review+integrate → H,
release → I). For each step name the role, the skill(s), and the exact CLI command where one exists
(`discover`, `baseline`, `plan`, `dispatch`, `evidence`, `accept`, `status`, `release-gate`, `resume`).
**Done when:** the structure test passes and every gate in §7 appears verbatim in intent.

### R-03 · Deepen the six role profiles and eight protocols
**Status:** Done (see `git log --grep R-03`) — roles have Mission/Model/Inputs/Outputs/Never, specialties and the §6 completion report; protocols have Rules + Enforced by; delegation defines precedence; `test_roles_protocols.py` passes
**Why:** `.migration/agents/*.md` (100–190 words) omit the temporary specialties (§3 "Temporary specialties"), the
model guidance (§3 "Model configuration") and the completion-report fields (§6: commit SHA, files, commands, exit
codes, test counts, evidence paths, limitations, follow-ups). Protocols (~80–125 words) are thin compared with §6,
§10 and §11.
**Files:** `.migration/agents/*.md`, `.migration/protocols/*.md`.
**Done when:** each role lists its specialties, inputs, outputs, forbidden actions and its completion report; each
protocol covers its spec section; the suite passes.

### R-04 · Dogfood the CLI on the catalog fixture (discover → baseline → plan → status)
**Status:** Ready
**Why:** acceptance criterion 4 (§13) — "discover an existing application, create an evidence-backed baseline and
generate a valid migration plan and task graph" — is only covered by unit fixtures in `test_records.py`.
**Steps:** copy `evals/fixtures/catalog/legacy` to a temp Git repo, commit it, `install --apply` from this checkout,
commit, then run `setup --skip-downloads`, `discover`, `baseline`, `plan`, `status`, `release-gate` (expect the gate
to refuse). Record exact outputs. Turn the sequence into an automated test in `test_cli.py` if it runs in seconds.
**Done when:** the sequence runs, `plan/tasks.json` validates, the gate refuses for the right reason, and the result
is recorded in `docs/VERIFICATION_REPORT.md`.

### R-05 · Independent review of the other agent's commits
**Status:** Ready — **assign to the agent that did not write the code**
**Why:** §1/§6 require an independent reviewer for consequential changes; the author's self-check does not count.
**Scope:** Claude's session commits `cf1ca0e..a596905` plus the relay commits after them (runtime `resume`/`accept`,
`migration.py`, `test_cli.py`, templates, docs, CI). Codex's own foundation (`3a50b29`) should be reviewed by Claude.
**Steps:** review the actual diffs (`git diff 3a50b29..HEAD -- .migration`), run the suite, check for correctness,
spec drift and false claims in the docs. Record findings with severity in `relay/LOG.md`; fix only after listing.
**Done when:** findings are recorded and each is fixed or explicitly accepted.

### R-06 · Pilot coverage for WASM CSR
**Status:** Ready (installs a Rust target with `rustup target add wasm32-unknown-unknown`; mention it to the owner)
**Why:** `doctor` reports `wasm32-unknown-unknown` and `trunk` missing; the pilot reports `wasm-csr: unmeasured`.
**Steps:** add the target, extract the browser-safe part of the replacement into a crate that compiles for
`wasm32-unknown-unknown` with no server-only deps, add a `cargo check --target wasm32-unknown-unknown` step to the
pilot report and CI.
**Done when:** the pilot reports `wasm-csr` from an executed check, not an assumption.

### R-07 · Pilot coverage for PostgreSQL parity
**Status:** Ready (podman is available here; docker is not)
**Why:** pilot reports `postgresql: unmeasured`; §12 lists "Express CRUD + PostgreSQL" as a required fixture.
**Steps:** add a disposable PostgreSQL container fixture (podman or docker, whichever `doctor` finds), run the same
queries through the legacy and Rust paths, compare nulls, ordering, pagination and unique-constraint errors.
**Done when:** the comparison runs locally and in CI, or is recorded as blocked with the exact reason.

### R-08 · Remove the redundant /tmp worktrees
**Status:** Needs owner (P-3)
**Why:** `/tmp/ridge-orca-runtime`, `/tmp/ridge-records`, `/tmp/ridge-evals-2811` were Codex's worker worktrees.
Their content is fully consolidated in commit `3a50b29`; they are detached at `4807f35` with untracked files only.
**Steps:** `git -C /home/jolupa/orca/projects/rust-migration worktree remove --force <path>` for each, then
`git worktree prune`.

### R-09 · Live Orca smoke test of the director path
**Status:** Needs owner (P-1)
**Why:** acceptance criterion 3 (§13); the adapter is only tested against `OrcaDouble` (`test_runtime.py`).
**Steps:** create a throwaway fixture repo, `orca repo add` it, open an agent in it, run `migration.py start --here`
and `resume` (creates one real Orca Run), then — only with approval, because it spends model usage — `dispatch` one
trivial contract and `resume` after the worker finishes. Record every receipt in `docs/VERIFICATION_REPORT.md`.

### R-10 · Push the branch, run CI, open a PR to main
**Status:** Needs owner (P-2)
**Steps:** `git push -u origin jolupaa/rust-migration-studio`, watch `.github/workflows/ci.yml`, fix failures,
`gh pr create` with a summary and the verification report.

### R-11 · Evaluate and pin more external skill packs
**Status:** Ready
**Why:** §8 lists candidates (Orca official skills, Superpowers, SwiftUI Agent Skill, Android skills, Anthropic
webapp-testing, skill-creator, Google migrate-to-rust); only `rewrite-typescript` is pinned in
`.migration/integrations/skill-packs/manifest.json`.
**Steps:** for each candidate record upstream URL, commit, license, notice, per-file SHA-256, clients, roles; include
only Markdown packs whose license permits redistribution; otherwise document an optional install path.

### R-12 · Live model evaluation baseline
**Status:** Needs owner (P-4: budget)
**Why:** §12 comparisons (plain agent / external skills / first-party skills / full studio) are implemented in
`evals/runner/evaluate.py --live` but never run. No results may be claimed until they are.

### R-13 · Release preparation
**Status:** Blocked (after R-01…R-05 and R-10)
**Steps:** rerun every check in `docs/VERIFICATION_REPORT.md` at the release commit, update CHANGELOG/VERSION,
**delete `HANDOFF.md` and `relay/`** from the published template (they hold local paths and session IDs), tag only
with owner approval.

---

## Spec acceptance criteria (§13) — coverage

| # | Criterion | Status | Evidence / remaining task |
| --- | --- | --- | --- |
| 1 | Clean checkout previews, installs, preserves host files, upgrades safely | Met | `test_cli.py`, `test_distribution.py` |
| 2 | Client config and skill discovery; overrides validate against real capabilities | Partly | Codex catalog validated live; Claude catalog path not run live; skills complete (R-01 done) |
| 3 | Director creates/resumes a real Orca Run, dispatches, recovers without duplicates | Partly | Double-tested only (`test_runtime.py`); live run R-09 |
| 4 | Discover an app, evidence-backed baseline, valid plan and task graph | Partly | Unit fixtures in `test_records.py`; dogfood R-04 |
| 5 | Full-stack fixture: migrated slice, legacy/new comparison, independent review | Partly | Pilot comparison passes (`evals/results/pilot-2026-11-28.json`); review via records flow not yet recorded |
| 6 | Parity matrix rejects missing evidence, stale commits, invalid statuses, unapproved exclusions | Met | `test_records.py` |
| 7 | Automated tests incl. adverse and recovery cases | Met | 47 tests; list in `docs/VERIFICATION_REPORT.md` |
| 8 | Documentation of setup, usage, customization, troubleshooting, verification, limitations | Met | `docs/*.md`, skills, workflows, roles and protocols, each structure-tested |
| 9 | Nothing unsupported, fabricated or unlicensed presented as working | Ongoing | `docs/VERIFICATION_REPORT.md` "Not run" table; keep it truthful |

## Spec milestones (§13) — coverage

| Milestone | Status |
| --- | --- |
| 1 Foundation | Done |
| 2 Orchestration | Done against the double; live pending (R-09) |
| 3 Migration knowledge | Skills, workflows, roles and protocols complete (R-01–R-03); more external packs pending (R-11) |
| 4 Verification | Done (records, schemas, gates, templates) |
| 5 Tool integration | Done for detection and CI; WASM/DB pending (R-06, R-07) |
| 6 Evaluations | Offline done; live pending (R-12) |
| 7 End-to-end pilot | Backend + Chromium web done; other platforms pending |
| 8 Release preparation | Pending (R-13) |

---

## Done

| Task | Commit | Agent |
| --- | --- | --- |
| Installer/updater, skill catalog, role skills, profiles, protocols, workflows, skill stubs | `3a50b29` | Codex |
| Orca runtime adapter, capability detection, team/settings config (worker) | `3a50b29` | Codex worker |
| Records, schemas, discovery, gates (worker) | `3a50b29` | Codex worker |
| Eval cases, fixtures, evaluator, pilot runner (worker) | `3a50b29` | Codex worker |
| Consolidate /tmp worker outputs into this worktree | `3a50b29` | Claude |
| Fix runtime test double (`agent list`), director identity tests | `cf1ca0e` | Claude |
| `migration.py` CLI, `runtime.resume`, `runtime.accept`, end-to-end CLI test, `.gitignore` profile fix | `94eb905` | Claude |
| Record templates, first live pilot | `2064dea` | Claude |
| Docs, CI, verification report, director commands | `9a50421` | Claude |
| Relay notes out of host installs | `a596905` | Claude |
| Relay documentation package (`HANDOFF.md`, `relay/`) | `40ef2c5` | Claude |
| R-01: skill structure test and 19 rewritten skills | `git log --grep R-01` | Claude |
| R-02: workflow structure test and 11 rewritten workflows | `git log --grep R-02` | Claude |
| R-03: roles and protocols structure test and rewrite | `git log --grep R-03` | Claude |
| Self-running relay: `relay/turn.py`, `relay/STATE.json`, two Orca automations (O-5, A-12) | see `git log -- relay/turn.py` | Claude |
