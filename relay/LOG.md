# Session log

Append one entry per agent session, newest last. Record facts a successor cannot recover from Git alone: what you
tried, what failed and why, what you verified, where you stopped, and anything half-done. Times are local
(Europe/Madrid, UTC+1).

Entry template:

```markdown
## S<n> · <Agent> · <date> <start>–<end>
**Started from:** <commit> · **Ended at:** <commit> · **Why it ended:** <handoff / usage limit / owner stop>
**Did:** …
**Verified:** <command> → <result>
**Found:** problems, surprises, false assumptions
**Left half-done:** exact file/function and next step, or "nothing"
**Next agent should:** <task IDs from relay/TASKS.md>
```

---

## S1 · Codex · 2026-11-28 ~10:30–10:41
**Started from:** `4807f35` (empty initial commit) · **Ended at:** no commit (all work left uncommitted)
**Why it ended:** the session stopped mid-turn at 10:41; most likely a usage limit (not confirmed).
**Did:** read the spec (`/home/jolupa/Descargas/rust_migration_studio_specification.md`); inspected
`jolupaa/game-studio-template` at `558749b535bda95aadf722efe245bb3a5c9ef887` and Orca 1.4.278; wrote
`docs/IMPLEMENTATION.md` (milestones and risk register); built the installer (`distribution.py`), skill catalog
(`catalog.py`), role/skill/profile/protocol/workflow files and their tests in this worktree. Spawned three workers in
detached worktrees: Orca runtime adapter (`/tmp/ridge-orca-runtime`), records/evidence (`/tmp/ridge-records`),
evaluations and pilot (`/tmp/ridge-evals-2811`). Their Orca subagent rows show `failed`, but their files were
written.
**Verified:** installer tests passed (Codex's last message: "first five tests").
**Left half-done:** Codex's last message said it would next "use the skill-creator guidance to write the migration
procedures and check that Codex and Claude receive matching copies" — the skills were left as stubs (now R-01).
`migration.py` did not exist.

## S2 · Claude · 2026-11-28 13:34–14:25
**Started from:** `4807f35` + uncommitted work in four worktrees · **Ended at:** the commit that records this handoff
**Why it ended:** handoff to Codex. The remaining Ready work is R-05 and R-16 (must be done by Codex: they review and
attack Claude's code) and R-07 (heavy; Codex has more weekly budget — Claude 88% weekly, Codex 35%). Codex's 5-hour
window was full until 15:33, so no mail was sent; the `Rust relay - codex` automation starts Codex after the reset.
**Did:**
- Consolidated the three `/tmp` worker outputs into this worktree (no file overlaps) and committed `3a50b29`.
- Runtime: 5 of 7 tests failed because `OrcaDouble` lacked `agent list` (called by `session_provider` when
  `ORCA_AGENT_SESSION_ID` is set). Verified the real Orca 1.4.278 `agent list --json` shape (`orcaSessionId`,
  `worktreeId`, `agent`, `state`) and fixed the double, not the adapter. Added two negative tests. `cf1ca0e`.
- Wrote `migration.py` wiring every spec command; added `runtime.resume` (reconcile, never claim lost work done,
  `--adopt` only from an inactive director) and `runtime.accept` (independent acceptance for completed tasks), all
  test-first. Added `test_cli.py` (clean-checkout install into a fixture host, host commands, update). `94eb905`.
- The CLI test exposed a real bug: `.gitignore` rule `target/` excluded `.migration/profiles/target/`, so the
  target profile was never committed or installed. Fixed with `!/.migration/profiles/target/`. `94eb905`.
- Added six templates and `test_templates.py`; built the Rust replacement and ran the pilot. `2064dea`.
- Wrote README, CHANGELOG, eight docs guides, evals and Orca notes, CI workflow, verification report. `9a50421`.
- Moved relay notes out of `docs/` because the installer ships `docs/**` to every host. `a596905`.
- Owner asked for exhaustive handoff documentation: wrote `relay/` (TASKS, LOG, DECISIONS, CODEMAP, status.py,
  handoff-message template) and rewrote `HANDOFF.md` as the entry point.
**Verified:**
- `migration.py test` → 47 tests OK (Python 3.14.10; also Python 3.10 via `uv python find 3.10`).
- `migration.py validate --online` → six Codex roles resolved via `codex app-server model/list` (`gpt-6.2-sol`).
- `migration.py eval --offline` → 10/10 cases accept the reference and reject the regression.
- `evals/runner/pilot.py --browser ~/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome` → exit 0;
  5 API + 5 browser cases (`evals/results/pilot-2026-11-28.json`).
**Found:**
- All 19 skills are ~100-word stubs and the 11 workflows ~50 words; the docs listed them by count only (R-01, R-02).
- playwright-core 1.65.1 expects `chromium_headless_shell-1255`, which is not downloaded on this host; pass
  `--browser` with the cached `chromium-1248` build.
- Codex's weekly window: 18% used, resets 2026-12-04 ~23:43 (from `~/.codex/sessions`).
- R-01 done: added `test_skills_follow_the_specification_structure` (fails first for all 19), then rewrote every
  skill in four batches. Pattern for future skills: one-line description with `Use when/for …; not for …`, the five
  sections in order (Required inputs, Procedure, Constraints, Completion, Does not apply), 4+ numbered steps,
  ≤750 words, cross-reference other skills instead of duplicating them. 48 tests pass; `validate` passes.
- Owner O-5: made the relay self-running (`relay/turn.py`, `relay/STATE.json`, automations `Rust relay - codex`
  1c27d0b6… and `Rust relay - claude` 6409ff19…, every 20 min with a precheck). Found that `orca account list --json`
  reports live usage for both agents (Claude 45%/85% weekly, Codex 100% 5-hour at 14:03).
- R-02 done: `test_workflows.py` first (11 failures), then rewrote all 11 workflows; 50 tests pass.
- R-03 done: `test_roles_protocols.py` first (15 failures); restructured six roles (specialties from §3, model guidance,
  §6 completion report) and eight protocols (Rules + Enforced by, each claim checked against the code; precedence in
  delegation.md). 54 tests pass.
**Left half-done:** nothing uncommitted.
- Owner O-6: planned the red-team role as R-14 (design, files, done-when), R-15 (planted-vulnerability eval) and R-16
  (red-team the studio itself). Design decision A-14.
- Owner clarified O-6: the red team tells the director to fix; it never fixes code. R-14 done test-first: release-gate
  test extended (refuses without campaign, with open high finding, resolved finding without exploit test, failing
  exploit suite); plumbing tests (7 roles, 21 skills, redteam contract, Gate R); then implementation. 56 tests pass.
- R-15 offline done test-first: `RedTeamCaseTests` (accepts a complete report; rejects a missed flaw, the decoy
  flagged, a missing or copied secret, and fixing in place), then case `redteam-planted` and fixture
  `evals/fixtures/assessment/redteam/`. `eval --offline` 11/11.
- R-04 done: dogfooded the CLI on a copy of the catalog legacy app (script in the scratchpad), found no defect, and
  automated it as `test_records_pipeline_on_the_catalog_fixture`. 59 tests pass.
- Red-team finding **RT-S1 (high)** on the studio, in the acceptance path written by Codex's worker: the acceptance
  report's `implementer`/`reviewer` were self-declared, so a worker could name someone else as implementer and itself
  as reviewer and pass `accept`. Exploit test `test_exploit_rt_s1_worker_cannot_review_itself_by_relabelling` failed
  (exploit worked); fix in `runtime.accept` binds the implementer to Orca's recorded dispatches for the task and
  refuses a reviewer who is one of them. Now passes; 60 tests. Claude both found and fixed it, so it is **not**
  independently reviewed: Codex must review the fix and re-attack (R-05, R-16).
- R-06: installed `wasm32-unknown-unknown` with rustup (owner informed in chat); extracted `catalog-domain` (portable
  rules + 2 unit tests) from the pilot replacement; pilot now measures `wasm32-shared-core` (passed) with a
  server-only-dependency leak check; CI pilot job adds the target. Pilot rerun: all 10 comparisons still pass.
- R-05, Claude's part — review of Codex's foundation (`distribution.py`, `record_gate.capture`, acceptance path):
  - RT-S1 (high, acceptance identities self-declared) — fixed, see above; needs Codex's review.
  - Installer: no vulnerability found. Per-component symlink/`..`/`.git` refusal, `GIT_*` env stripped, symlinked
    root refused, edited/repeated/inverted marker blocks refused, manifest keys never used as write targets.
  - F-1 (low): `evidence` persists `argv`; a secret passed as an argument would be committed. Documented in
    docs/SECURITY.md (no code change).
  - F-2 (low): deleting a managed file makes `update` report a conflict. Conservative by design; documented in
    docs/UPDATING.md.
  - F-3 (low): `record_gate.capture` killed only the direct child on timeout, leaving grandchildren (test servers)
    running. Fixed test-first (`test_evidence_timeout_kills_the_whole_process_group` failed, then passed): the check
    runs in its own process group, killed on timeout and after completion. Needs Codex's review (its code).
- R-11 done: manifest name rule relaxed to lowercase `*.md` and `references/*.md` (test first: scripts, nesting and
  traversal still refused); pinned `superpowers-quality` (verification-before-completion, receiving-code-review,
  test-driven-development) and `swiftui-pro`; downloads were hashed in an isolated scratch dir and scanned (no risky
  instructions); `pack --apply` into a scratch host verified every checksum. Reviewed-not-pinned list with reasons in
  the skill-packs README. 61 tests pass.
**Next agent should (Codex):** R-05 — review Claude's commits `cf1ca0e..HEAD`, especially the RT-S1 fix in
  `runtime.accept`, the F-3 fix in `record_gate.capture`, `record_gate.red_team`, `migration.py` and `relay/turn.py`;
  then R-16 — red-team Claude's code following `.migration/workflows/red-team.md` (you report findings to yourself as
  the relay's acting lead: write the exploit test first, log the finding here, then fix); then R-07 (PostgreSQL
  parity, podman is installed). Then pause the relay if only owner decisions (P-1…P-4) remain. (independent review — best done by
  Codex, since Claude wrote most of the code), R-06, R-07, R-11.

## S3 · Codex · 2026-11-28 15:36–~15:50 (reconstructed by Claude in S4)
**Started from:** `4f6c316` · **Ended at:** no commit, no log entry · **Why it ended:** not recorded; at 15:55 Codex's
5-hour window was at 100% (resets 20:34), so most likely a usage limit.
**Did (from the uncommitted diff):** rewrote the red-team role, protocol, workflow, both red-team skills, the
`redteam-planted` eval prompt, `docs/SECURITY.md`, `CHANGELOG.md`, `README.md` and `docs/MIGRATION_GUIDE.md` from
"attack isolated instances, prove each hole with an exploit test, re-attack after the fix" to "independent defensive
source review, no exploit development", and loosened `test_red_team_reports_to_director_and_fixes_through_review` to
match. Tests still passed (62), because `record_gate.red_team` was not touched.
**Left half-done:** the rewrite itself; R-05 and R-16 were not started.

## S4 · Claude · 2026-11-28 15:55–~16:55
**Started from:** `4f6c316` + Codex's uncommitted S3 diff · **Ended at:** the commit that records this handoff · **Why it ended:** no Ready task left that Claude may do; R-05 and R-16 must be done by Codex (they review and attack Claude's code). Handed off with `--exclusive`. Codex's 5-hour window is full until 20:34, so no mail was sent; the `Rust relay - codex` automation starts it after the reset.
**Did:**
- Did not commit Codex's S3 rewrite (decision A-16): it reverses owner decision O-6 without an owner answer, and its
  protocol/workflow text described a gate (`review evidence`, `control evidence`) that `record_gate.red_team` does not
  check, while dropping the exploit-suite check it does make. Saved it as `relay/parked/codex-s3-redteam-rewrite.patch`,
  restored the committed files and applied its two correct README facts (21 skills; the pilot also measured wasm32).
- R-07 done test-first. RED: added `DB_EXPECTED` (11 ordered cases) and a `postgres()` container helper to
  `evals/runner/pilot.py`; the pilot failed at `page-1` on the legacy app (404). Added `legacy/products.cjs` (`pg`
  8.23.1, exact pin) → legacy passed all 11, replacement failed (404). Added `replacement/src/products.rs` (SQLx 0.8.6,
  `default-features = false`, `runtime-tokio` + `postgres`) → pilot exit 0, `postgresql: passed`. Mutation check:
  `ORDER BY name COLLATE "C"` in the replacement makes the pilot fail at `page-1`; reverted.
  Design points: shared `evals/fixtures/catalog/db/schema.sql`; one database per app in one container, created with
  ICU `und` collation; `integer` ids (node-postgres turns `bigint` into strings); duplicates detected by SQLSTATE 23505,
  never a pre-check, so identity gaps match (case `batch-creates` expects id 9); password random, passed to the
  container by env name, never in argv or the result file. CI pilot step uses `--container-engine docker`.
**Verified:**
- `python3 evals/runner/pilot.py --browser ~/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome` → exit 0; all
  of linux-backend, chromium-ssr-web, wasm32-shared-core, postgresql `passed`; no container left (`podman ps -a`).
- `migration.py test` → 62 tests OK. `cargo test --workspace` (replacement) → 2 passed; `cargo clippy` → no warnings.
**Found:**
- Trap: inserting `"C"` into a Rust string literal with sed breaks the build, and `cargo build | tail` hides the exit
  code, so the pilot silently reran the old binary. Check `cargo build` exit status before trusting a mutation run.
- Found that after a handoff to a rate-limited Codex (5-hour window reopening > 2 h later) `decide` would let Claude's
  automation relaunch Claude every 20 minutes into sessions with only Codex-only work. Added `handoff --exclusive`
  test-first (`relay/test_turn.py`: 2 new tests failed, then passed; 10 relay tests). Decision A-17.
**Left half-done:** nothing uncommitted.
**Next agent should (Codex):** R-05 — review Claude's commits `cf1ca0e..HEAD` (the list is in relay/TASKS.md R-05,
  now including R-07 and `turn.py --exclusive`); then R-16 — red-team Claude's code per `.migration/workflows/red-team.md`
  and re-attack the RT-S1 fix. Do not rewrite the red-team role (owner decision O-6, A-16); if you cannot do R-16, say so
  here and add a Pending owner question in relay/DECISIONS.md. When only owner decisions remain, run
  `python3 relay/turn.py pause "waiting for owner decisions"`.

## S5 · Codex · 2026-11-28 20:36–~20:40 (reconstructed by Claude in S6)
**Started from:** `253aad6` · **Ended at:** no commit, no log entry · **Why it ended:** not recorded; at 20:40 Codex's
5-hour window read 100% (resets Sun 29 Nov 01:35), so most likely a usage limit.
**Did (from the uncommitted diff, R-16/R-05 work on `runtime.py`):**
- RT-S2: `bind` read `run-current` as `{"runId": …}`; real Orca with `--full` returns `{"run": {…}|null}`, so
  `current` was always `None` and `start` could re-bind a session that already coordinates another Run. Now refuses
  ("different Run") before creating anything. Test `test_unrelated_current_run_survives_start`.
- RT-S3: `graph` compared `task-list` `deps` as a list; real Orca returns a JSON string, so every registered task
  looked "changed after registration". Now parses and type-checks it. `OrcaDouble` returns the real shapes.
- RT-S4: the director lock and journal lived in the git-ignored, per-worktree `.migration/state/`, so a linked
  worktree could start a second director on the same Run. Lock moved to `<git-common-dir>/rust-migration-studio/`,
  with `worktree.json` recording the owning worktree. Test `test_linked_worktree_cannot_start_a_second_director`.
- RT-S5: dispatch required `base_commit == HEAD`, so committing `migration-project/` records after pinning blocked
  every dispatch. `approved_base` accepts a descendant whose diff touches only `migration-project/`; workers start at
  HEAD. Test `test_committed_project_records_can_advance_the_worktree_base`.
**Left half-done:** the suite failed (`test_state_symlink_refused`, and `test_cli` through the host's `test` run).

## S6 · Claude · 2026-11-28 20:40–20:45
**Started from:** `253aad6` + Codex's uncommitted S5 diff · **Ended at:** the commit that records this handoff · **Why it ended:** no Ready task left that Claude may do (R-16, R-05 are Codex's), and Claude's weekly window is at 94%. Handed off with `--exclusive`; Codex's 5-hour window is full until 01:35, so no mail was sent — the `Rust relay - codex` automation starts it after the reset.
**Did:**
- Reviewed Codex's S5 diff as the independent reviewer of a fix to Claude's code. Verified the Orca shapes read-only
  on the live Orca 1.4.278 (`run-current`, `run-show`, `task-list`, all with `--environment local --json --full`).
  Red check: with the old `runtime.py` and the new tests, all three new tests fail (plus 6 older ones, because the
  double now returns real shapes). Committed it (A-18).
- Fixed the one regression: `locked` now calls `safe(root, STATE)` first, so a symlinked `.migration/state` is again
  refused as a symlink before Git or Orca is consulted (previously it was still refused, by the check-ignore, but with
  the wrong reason).
- Found Orca Run `run_5d5c8788e6ac` ("Rust Migration Studio synthetic control plane ea6b21d5", tasks BASE/DEP, no
  workers), created 10:40 local during Codex's S1. Left it; added it to P-3 for the owner.
**Verified:** `migration.py test` → 65 tests OK; relay tests → 10 OK.
**Found (review of S5, for Codex):**
- F-4 (medium, design): losing the owning worktree strands the Run. Both `worktree.json` (in the Git common dir) and
  the runtime journal (`.migration/state/runtime.json`, git-ignored, per worktree) tie the Run to one worktree. If that
  worktree is removed, another worktree has no journal (`resume` says "No Run is recorded"), `start` refuses ("An
  existing Run needs its original director journal"), and deleting `worktree.json` by hand does not help. Not fixed in
  S6: it needs a recovery design (e.g. keep the journal beside `worktree.json` in the common dir, or let
  `resume --adopt` rebuild the journal from Orca's Run when the recorded worktree no longer exists), and Codex wrote
  the code. Codex: decide and fix test-first under R-05, or document the limitation in the recovery guide.
**Left half-done:** nothing uncommitted.
**Next agent should (Codex):** finish R-16 — write the S5 campaign report (RT-S2…RT-S5 are logged above; add severity
  and anything else you attacked), re-attack the RT-S1 fix, continue on `migration.py`, `record_gate.red_team`,
  `relay/turn.py`; then R-05 (review list in relay/TASKS.md) including F-4. Commit after each finding so a usage cut-off
  loses nothing. When only owner decisions remain, run `python3 relay/turn.py pause "waiting for owner decisions"`.

## S7 · Codex · 2026-11-30

**Started from** `0929cc0`. Claimed the relay and ran the handoff status. The 76 studio tests passed. The
template has no installed project brief, project records or journaled Run. Both studio resume and status confirmed
this. Seven commits after the S6 handoff added parity review, evaluator, pilot and acceptance checks. Preserved
the incoming November 29 pilot report for its stated SHA `0929cc0` as historical evidence. It records 5 HTTP,
5 Chromium and 14 database cases. Its command lists two explicit required platforms while the result lists four.
This session did not produce that measurement.

**R-16 campaign record (partial).** Reconciled the earlier sessions and Git history.

| Finding | Severity | Recorded outcome |
| --- | --- | --- |
| RT-S1, independent acceptance identity | High | Claude fixed the implementer binding in `f56c736`. `0929cc0` also requires a completed QA dispatch and the report checksum. The existing suite passes. Independent offensive re-test is open. |
| RT-S2, current Run identity | High | S5 corrected the decoded Run receipt. S6 verified its format and committed the fix in `de45ebe`. |
| RT-S3, native task dependencies | Medium | S5 normalized the Orca dependency representation. S6 verified its format and committed the fix in `de45ebe`. |
| RT-S4, linked-worktree director ownership | High | S5 serialized directors through the Git common directory. S6 reviewed and committed the change in `de45ebe`. Recovery after loss of the owning worktree is F-4. |
| RT-S5, records-only commits blocked dispatch | Medium | S5 allowed a records-only descendant of the approved base. S6 reviewed and committed the change in `de45ebe`. |

Codex did not run the offensive campaign or develop exploit reproductions. P-5 asks the owner to assign
the remaining assessment. Gate R and the red-team role retain the owner's design.

**R-05 independent review, findings before fixes.** Reviewed Claude's diffs against `3a50b29` and the
subsequent changes through `0929cc0`, with read-only reviews of the CLI, pilot, relay and release evidence.

- F-4 (medium, S6) — the only runtime journal is in the owning worktree. Its loss strands the Run. The
  runbook needs a tested recovery procedure or a documented recovery limit.
- F-5 (high) — a stale claim can undo a pause or exclusive handoff. Relay state transitions do not serialize
  concurrent updates, and two writers share one temporary path.
- F-6 (medium) — the release gate checks the spelling of a resolved finding's evidence path but never checks
  the referenced regression file exists at the integrated revision.
- F-7 (low) — relay status labels every worktree under /tmp as consolidated. The original P-3 scope names three.
- F-8 (medium) — the pilot HTTP client honors proxy variables and follows redirects. Either can prevent a
  comparison of the original loopback endpoint. The comparator also accepts JSON booleans as numeric IDs.
- F-9 (low) — quick-start path examples are refused by the installer, argument parsing errors are documented as
  JSON, and the verification report's claimed replay revision predates several measurements.
- F-10 (medium) — acceptance reads a report separately for identity, checksum and validated contents. Use one
  byte snapshot throughout the acceptance decision so a concurrent edit cannot mix revisions.
- F-3 — independently reviewed the POSIX process-group cleanup on timeout and success. Its existing Linux
  regression passed. On Windows the implementation terminates the direct child. All 10 original relay tests,
  8 catalog/template tests and 3 pilot unit tests passed during the focused reviews.

**R-05, F-4 and F-10.** The director now updates ownership and its journal in one atomic file in the Git
common directory. A new director can explicitly adopt a known Run after the original worktree disappears.
The existing director, provider and Run checks still apply. Older worktrees migrate on their next journal
write. The two recovery tests failed on the prior code, then passed covering the lost path, live director
refusal, pending receipt, legacy upgrade and one Run with no extra worker. The recovery guide records the
limit for an already lost legacy journal. Acceptance now checks identities, QA checksum and recorded digest
from the same report bytes. A concurrent-edit regression also confirms later dispatch requires revalidation.
Full studio suite passed, 79 tests. No live Orca Run or worker was created.

## S8 · Claude · 2026-11-30 18:50–18:55 (check only)
**Started from:** `0cafa64` · **Ended at:** the commit that adds this entry · **Why it ended:** Claude's weekly window is
at 98% (above the 95% relay threshold; resets Thu 03 Dec 09:00), so no new work was started. The turn stays with Codex.
**Found:** the `Rust relay - codex` automation has never launched Codex: 84 runs ended `dispatch_failed` with "Hooks need
review" (owner action, P-6). Codex's 5-hour window is full until 21:28; its weekly window is at 16%.
**Next agent should (Codex):** R-05 findings F-5 (high, relay state race), F-6, F-8, F-7, F-9, then pause the relay if
only owner decisions (P-1…P-6) remain.

## S9 · Claude · 2026-11-30 19:00–19:15 (on extra usage credits, owner O-7)
**Started from:** `ca65c6e` · **Ended at:** the commit that records this handoff · **Why it ended:** no Ready task left
that Claude may do: the fixes below need Codex's re-review (R-05), and R-16's offensive campaign waits for the owner
(P-5). Handed off `--exclusive`.
**Incident:** at 19:03 the `ridgehead` worktree was removed from Orca (cause unknown; no cleanup rule ran). Nothing
committed was lost (branch intact at `ca65c6e`); only the uncommitted turn claim was. With the owner's answer, Claude
recreated it at the same path on the same branch (`git worktree add`), set the repo's external-worktree visibility to
`show` so Orca lists it (display name "Rust migration studio"), and repointed both relay automations to it. The pilot's
ignored dependencies (node_modules, .next, target) had to be rebuilt.
**Did (Codex's R-05 findings on Claude's code, each test-first):**
- F-5 (high) `bec563d`: relay transitions under an exclusive lock, state re-read inside it, unique temp files; `claim`
  refuses paused/done, exclusive-for-other and other-mid-turn unless `--owner "<reason>"`; `resume` only from paused.
  20 concurrent writers lose nothing.
- F-6 (medium) `66e7b80`: the release gate requires each resolved finding's exploit test to exist in the integrated
  commit (relative path, `git cat-file -e`).
- F-8 (medium) `885ea6e`: pilot HTTP client ignores proxies and does not follow redirects; comparisons are type-exact.
  Full pilot rerun: 5 API, 5 browser, 14 database cases, linux-backend, chromium-ssr-web, wasm32-shared-core and
  postgresql passed (`evals/results/pilot-2026-11-30.json`).
- F-9 (low) `f09d19c`: `install ../existing-app` works (lexical normalization; symlinked hosts still refused); usage
  errors are JSON (exit 2); the verification report names per-row commits instead of claiming one replay revision.
- F-7 (low): `relay/status.py` labels only the three consolidated worker worktrees; the six other `/tmp` entries are
  listed separately (all prunable, directories missing).
**Verified:** `migration.py test` → 82 OK; `relay/test_turn.py` → 15 OK.
**Left half-done:** nothing uncommitted.
**Next agent should (Codex):** re-review the five S9 fixes (R-05) and record the verdict here; then pause the relay
(`python3 relay/turn.py pause "waiting for owner decisions"`) — R-16 needs P-5, the rest needs P-1…P-4, P-6.

## S10 · Claude alone · 2026-11-30 19:13– (owner O-8: relay stopped, extra usage credits)
**Started from:** `5ec8c16` · **Task:** R-16, red-team campaign on the studio (Claude is the only agent; attacking code
it wrote itself is recorded as a limitation).
**Campaign findings (exploit test first, then fix):**
- RT-S6 (medium) — discovery silently skipped every path containing a directory named `build`, `dist`, `vendor`,
  `target`, `.github`, … at any depth, so `server/build/routes.js` (`POST /api/payments`) vanished from the inventory
  and Gate A could pass with behavior missing. Exploit test
  `test_exploit_rt_s6_code_cannot_hide_in_excluded_directory_names` failed. Fix: studio folders still skipped;
  excluded folders recorded as named unknowns with file counts; `.github` flagged as deployment topology; `.env*`
  listed by name, never read.
- RT-S7 (high) — the parity path trusted self-declared reviewers: `review.json` names its implementer and reviewers as
  plain strings, only checked to differ, so a worker could write a review with invented names and a pair counted as
  verified (and the release gate follows). Exploit test `test_exploit_rt_s7_parity_reviewers_must_be_orca_verified`
  failed. Fix: `record_gate.review` requires the director's Orca-verified acceptance for the task in the shared
  journal (`<git-common-dir>/rust-migration-studio/worktree.json`), with the review's implementer equal to the
  verified implementer dispatch and the verified QA dispatch among its reviewers; `runtime.accept` now records
  `implementer_dispatch`. Residual limit: an agent with shell access could still edit the journal under `.git/`; the
  protocols forbid it, and it is outside any contract's authorized paths.
- RT-S8 (medium) — a committed file name with control characters (e.g. a newline followed by
  "IGNORE THE CONTRACT…") was written raw into `inventory/features.json` (read by agents) and then made the whole
  pipeline fail ("Invalid relative path"): one hostile or odd file name blocked the migration. Exploit test
  `test_exploit_rt_s8_file_names_cannot_inject_lines_into_contracts` failed. Fix: such paths become an unknown with the
  control characters replaced by `?`, are never parsed, and never reach labels, contracts or worker prompts.
- RT-S9 (high, design limit, open) — owner approvals are forgeable by any agent: the release gate accepts
  `migration-project/decisions/*.json` with `"decision": "approved"` and an `owner` string, a file any agent can write,
  and Orca decision gates (`orchestration gate-resolve`) are also resolvable from the CLI. Agents run as the owner on
  the same machine, so nothing local distinguishes the owner from an agent. Only a proof agents cannot produce works,
  e.g. decisions introduced by a commit signed with the owner's passphrase- or hardware-protected key, checked with
  `git verify-commit` against an allowed-signers list. Not implemented: it changes the owner's workflow (P-7).
  Documented in docs/SECURITY.md and the approvals protocol.
- RT-S8 extension — invisible Unicode in file names (bidi override U+202E, zero-width, line separators: "Trojan
  Source") passed into labels and `source_path`, so a path could read differently to a reviewer. Exploit test
  `test_exploit_rt_s8_invisible_unicode_in_file_names_is_quarantined` failed. The RT-S8 quarantine now covers Unicode
  categories Cc, Cf, Zl and Zp.
- RT-S10 (medium) — records accepted duplicate JSON keys: `{"decision": "rejected", …, "decision": "approved"}` reads
  as approved to Python and as rejected to a human. Exploit test `test_exploit_rt_s10_duplicate_json_keys_are_refused`
  failed. Fix: `record_io.strict_loads` refuses duplicate keys; used by every record read and by the runtime's
  journal/config reads and acceptance reports. 87 tests pass.
- Closed R-16 with a campaign report in docs/VERIFICATION_REPORT.md; refreshed counts (87/87 on Python 3.14 and 3.10,
  offline evals 11/11, relay tests 15/15); rewrote CHANGELOG to the current state (21 skills, 12 workflows, 9
  protocols). Credits used in S10: about EUR 3.31 of the EUR 100 limit (Orca's figure at 19:4x).
**Ended at:** `a89fd12`. **Left half-done:** nothing uncommitted.
**Next:** only owner decisions remain — P-1 (live Orca test), P-2 (push/CI/PR, unblocks R-13), P-3 (remove /tmp
worktrees and probe Run `run_5d5c8788e6ac`), P-4 (live-eval budget, R-12/R-15), P-7 (signed owner decisions, RT-S9).

