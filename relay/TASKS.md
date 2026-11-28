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

### R-14 · Red-team role: an agent whose only job is to break the application
**Status:** Done (see `git log --grep R-14`) — redteam role, 2 skills, workflow (Gate R), protocol, release-gate check, schema/team/role-skills, doctor `security` scope, docs; 56 tests pass; `validate --online` resolves the role
**What the owner asked:** "an agent whose only purpose is to break your applications, find vulnerabilities and try
to hack the application. If it finds a way, it should tell the director to fix it." (clarified: the red team
reports; it does not fix the code itself)
**Design (decision A-14 in relay/DECISIONS.md):**
- New permanent role `redteam` (seventh role; the spec's six-role catalog is extended by owner decision O-6).
  Mission: attack, never build features. Targets, in order: (1) the **replacement** application being migrated
  (Axum backend, Leptos web/admin, native apps, UniFFI boundary, WASM bundles); (2) the **legacy** application, to
  tell pre-existing vulnerabilities from migration regressions; (3) the **studio itself** (installer, records,
  Orca adapter, evidence pipeline) when the owner points it at the template.
- Flow when it breaks something: **find → prove → tell the director → director has it fixed → independent review →
  re-attack.** The red team never fixes the code itself (owner clarification, O-6).
  1. Prove it: a minimal, deterministic exploit reproduction committed as a failing regression test in the red
     team's authorized test path (for example `tests/security/<FINDING-ID>/`) against an isolated instance.
  2. Tell the director immediately through Orca (`orca orchestration ask` from the worker, or its `worker_done`
     report): finding ID, severity (critical/high/medium/low), affected feature/platform, attack path, reproduction
     command, impact, suggested fix. Critical and high findings block the feature's parity status and the release
     gate until closed.
  3. The director issues a fix contract to the role that owns the vulnerable code (`rust`, `client` or `release`),
     scoped to those paths, with the exploit test as an acceptance criterion.
  4. A session other than the fixer reviews the fix (QA security reviewer), and the red team re-attacks: it reruns
     every exploit test at the new SHA and tries variants. A finding closes only when its exploit test fails to break
     the integrated commit; the release gate checks this (`record_gate.red_team`).
- Rules of engagement (new protocol `.migration/protocols/red-team.md`): only isolated local or staging instances
  with synthetic data; never production, third-party services, real accounts or shared infrastructure; no denial of
  service beyond the local instance; no data exfiltration outside the sandbox; findings and payloads stored
  sanitized; secrets found are reported by location, never copied. Owner approval needed for anything else.
- When it runs: after each vertical slice is integrated, before Gate H acceptance of security-sensitive features,
  and as a full campaign before the release gate. Continuous mode: it may keep attacking between campaigns while
  workers are idle, within the worker limit.
**Files to add or change:**
- `.migration/agents/redteam.md` (role profile in the R-03 structure; specialties: web/API attacker, auth and session
  attacker, mobile/binary attacker, supply-chain and dependency auditor, fuzzing engineer, studio-harness attacker).
- `.migration/skills/adversarial-security-testing/SKILL.md` (attack-surface mapping from the inventory, OWASP ASVS /
  Top 10 and MASVS checklists, IDOR and authz bypass, injection, SSRF, XSS/CSRF/CORS, session fixation and token
  replay, race conditions, upload and path traversal, rate limits, insecure mobile storage, deep-link hijacking,
  secrets in WASM bundles and bindings, dependency advisories, fuzzing with `cargo fuzz` / property tests) and
  `.migration/skills/exploit-regression-tests/SKILL.md` (turn every finding into a deterministic test).
- `.migration/workflows/red-team.md` (campaign workflow; add its gate to `test_workflows.py`).
- `.migration/protocols/red-team.md` (rules of engagement, with an `## Enforced by` section).
- Role plumbing: `ROLES` in `runtime.py`, `catalog.py`, `records.py`; the `role` enum in
  `schemas/task-contract.schema.json`; `.migration/team.yaml` (`redteam`: provider and effort `high`, ideally a
  different provider/model from the implementers); `integrations/role-skills.json`; tests that assert six roles.
- Records and gates: `release/readiness.json` gains `red_team` (`pending` | `campaign_complete` with a
  `reports/` campaign file and its sha256 | owner-approved `not_applicable` with a reason). The campaign report holds
  `target_commit`, `attacker`, `scope`, `argv` and `exit_code` of the exploit suite, and `findings` (id, severity,
  state, `exploit_test`). `record_gate.check_release` refuses without it, with an open critical/high finding, with a
  resolved finding lacking its exploit test, or when the exploit suite still succeeds. Tests first.
- `doctor` scope `security` (cargo-audit, cargo-deny, cargo-fuzz, optional semgrep, OWASP ZAP, mobile tooling).
- Docs: README roles table, `docs/ORCHESTRATION.md`, `docs/SECURITY.md`, CHANGELOG.
**Done when:** tests prove the role validates and dispatches like the others; a contract for `redteam` passes the
schema; the release gate refuses with an open critical/high finding and passes once it is closed with an exploit test;
the workflow, protocol, two skills and role profile pass the structure tests; docs updated.

### R-15 · Prove the red team works: planted-vulnerability evaluation
**Status:** Offline part done (see `git log --grep R-15`): case `redteam-planted` with five planted flaws, a safe decoy and a canary secret; `eval --offline` 11/11. Live run of a real red-team agent against it still needs the P-4 budget (tracked under R-12).
**Why:** a red-team role is only useful if it actually finds things. §12 requires evaluations, not claims.
**Steps:** add `evals/fixtures/vulnerable-catalog/` — a copy of the catalog replacement with planted, documented
flaws (an IDOR, a missing auth check on an admin route, a reflected XSS, a path traversal, a secret in the WASM
bundle). Evaluator-owned answer key outside the red team's write scope. Offline case: the scorer accepts a findings
file that names every planted flaw with a passing exploit test and rejects one that misses any. Live (opt-in, needs
P-4 budget): run the red-team agent against the fixture and score recall and false positives.
**Done when:** the offline case passes in `eval --offline`; the live run is recorded or left pending P-4.

### R-16 · Red-team the studio itself
**Status:** Ready (in progress) — must be run by an agent that did not write the code under attack. S5: Codex found four runtime defects (RT-S2…RT-S5: Orca `run-current`/`task-list` shapes, linked-worktree second director, records commit breaking dispatch) and fixed them; Claude reviewed and committed the fix in S6 (relay/LOG.md S5/S6, A-18). Codex must still write its campaign report and continue the attack on the rest of Claude's code. Claude attacked Codex's acceptance path and found RT-S1 (see relay/LOG.md); Codex should attack Claude's code (`migration.py`, `runtime.resume`/`accept`, `record_gate.red_team`, `relay/turn.py`) and re-attack the RT-S1 fix. Codex's S3 session started rewriting the red-team role instead (parked, see A-16). If Codex will not run offensive tests against Claude's code, it records that in relay/LOG.md and adds a Pending owner question in relay/DECISIONS.md (who runs R-16); it does not change the role
**Why:** the installer, records and Orca adapter handle untrusted repositories; they are an attack surface too.
**Steps:** follow `.migration/workflows/red-team.md` against this template: path traversal and symlink tricks in the
installer, malicious `migration-project/` records, forged evidence receipts and acceptance reports, prompt-injection
text in host repositories, Orca receipt confusion, command injection through task contracts. Each finding becomes a
failing test in `.migration/tests/`, then a fix, then independent review.
**Done when:** a campaign report is in `relay/LOG.md`, every finding is fixed or accepted by the owner.

### R-04 · Dogfood the CLI on the catalog fixture (discover → baseline → plan → status)
**Status:** Done (see `git log --grep R-04`) — `test_records_pipeline_on_the_catalog_fixture` runs install → setup → discover → baseline → plan → status → release-gate on the catalog legacy app; result in docs/VERIFICATION_REPORT.md
**Why:** acceptance criterion 4 (§13) — "discover an existing application, create an evidence-backed baseline and
generate a valid migration plan and task graph" — is only covered by unit fixtures in `test_records.py`.
**Steps:** copy `evals/fixtures/catalog/legacy` to a temp Git repo, commit it, `install --apply` from this checkout,
commit, then run `setup --skip-downloads`, `discover`, `baseline`, `plan`, `status`, `release-gate` (expect the gate
to refuse). Record exact outputs. Turn the sequence into an automated test in `test_cli.py` if it runs in seconds.
**Done when:** the sequence runs, `plan/tasks.json` validates, the gate refuses for the right reason, and the result
is recorded in `docs/VERIFICATION_REPORT.md`.

### R-05 · Independent review of the other agent's commits
**Status:** Ready for Codex — Claude's part (review of Codex's foundation) is done, findings in relay/LOG.md S2; Claude also reviewed Codex's S5 runtime fix (S6, finding F-4 open for Codex). Codex must review Claude's commits `cf1ca0e..HEAD` (CLI, resume/accept, RT-S1 fix, red-team gate, templates, relay tooling) and review the F-3 fix in `record_gate.capture` (process-group kill on evidence timeout). Since S4 also: R-07 (`git log --grep R-07`: `evals/runner/pilot.py` container helper, `legacy/products.cjs`, `replacement/src/products.rs`) and the `--exclusive` handoff in `relay/turn.py`
**Why:** §1/§6 require an independent reviewer for consequential changes; the author's self-check does not count.
**Scope:** Claude's session commits `cf1ca0e..a596905` plus the relay commits after them (runtime `resume`/`accept`,
`migration.py`, `test_cli.py`, templates, docs, CI). Codex's own foundation (`3a50b29`) should be reviewed by Claude.
**Steps:** review the actual diffs (`git diff 3a50b29..HEAD -- .migration`), run the suite, check for correctness,
spec drift and false claims in the docs. Record findings with severity in `relay/LOG.md`; fix only after listing.
**Done when:** findings are recorded and each is fixed or explicitly accepted.

### R-06 · Pilot coverage for WASM CSR
**Status:** Done for the shared core (see `git log --grep R-06`): `catalog-domain` crate compiles for wasm32 with no server-only deps, measured by the pilot (`wasm32-shared-core: passed`) and in CI. A Leptos CSR app build (Trunk) is still unmeasured; add one if a CSR route is ever required.
**Why:** `doctor` reports `wasm32-unknown-unknown` and `trunk` missing; the pilot reports `wasm-csr: unmeasured`.
**Steps:** add the target, extract the browser-safe part of the replacement into a crate that compiles for
`wasm32-unknown-unknown` with no server-only deps, add a `cargo check --target wasm32-unknown-unknown` step to the
pilot report and CI.
**Done when:** the pilot reports `wasm-csr` from an executed check, not an assumption.

### R-07 · Pilot coverage for PostgreSQL parity
**Status:** Done (see `git log --grep R-07`) — `pilot.py` starts a disposable PostgreSQL 17.12 (digest-pinned; podman, else docker; CI uses docker) and runs 11 ordered database cases against `/api/products` in both apps (`legacy/products.cjs` on `pg` 8.23.1, `replacement/src/products.rs` on SQLx 0.8.6): collation order, null vs omitted, pagination, validation, 23505 → 409, batch rollback, identity gaps. Pilot `postgresql: passed` (`evals/results/pilot-2026-11-28-postgres.json`); a byte-order mutation is caught. Not covered: schema migrations, concurrency/isolation. CI job written, not yet run on GitHub (P-2)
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
Also ask the owner about Orca Run `run_5d5c8788e6ac` ("Rust Migration Studio synthetic control plane ea6b21d5",
two tasks BASE/DEP, no workers), created 2026-11-28 10:40 during Codex's S1 probing; leave it until the owner decides.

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
**Status:** Done (see `git log --grep R-11`) — pinned `superpowers-quality` and `swiftui-pro` (MIT, Markdown only, scanned); other candidates reviewed with reasons in `.migration/integrations/skill-packs/README.md`; real `pack --apply` verified checksums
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
| 4 | Discover an app, evidence-backed baseline, valid plan and task graph | Met (static) | `test_cli.py::test_records_pipeline_on_the_catalog_fixture` on the catalog legacy app; runtime baselining is done by QA workers per feature |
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
| 3 Migration knowledge | Done: skills, workflows, roles, protocols (R-01–R-03), three pinned external packs (R-11) |
| 4 Verification | Done (records, schemas, gates, templates) |
| 5 Tool integration | Done for detection, CI, wasm32 shared core (R-06) and PostgreSQL containers (R-07); Trunk CSR pending |
| 6 Evaluations | Offline done; live pending (R-12) |
| 7 End-to-end pilot | Backend, Chromium SSR web, wasm32 shared core and PostgreSQL done; iOS, Android pending |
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
| R-14: red-team role, skills, workflow, protocol and release-gate check | `git log --grep R-14` | Claude |
| R-15 (offline): planted-vulnerability evaluation case | `git log --grep R-15` | Claude |
| R-04: CLI dogfood on the catalog fixture, automated | `git log --grep R-04` | Claude |
| R-07: PostgreSQL parity in the pilot (disposable container, 11 cases, both stacks) | `git log --grep R-07` | Claude |
| R-06: portable `catalog-domain` crate, wasm32 check in pilot and CI | `git log --grep R-06` | Claude |
| R-11: two more pinned packs, manifest allows `references/*.md`, candidate review | `git log --grep R-11` | Claude |
| Self-running relay: `relay/turn.py`, `relay/STATE.json`, two Orca automations (O-5, A-12) | see `git log -- relay/turn.py` | Claude |
