# Verification report — studio 0.1.0 (pre-release)

Measured 2026-11-28 to 2026-11-30 on Linux x86_64 (CachyOS), Orca 1.4.278, Codex CLI 0.172.0, Claude Code
2.1.332, rustc/cargo 1.99.1, Node 26.8.1, Python 3.14.10 and 3.10. Rows were measured at different commits: each
recorded result names its commit (`evals/results/*.json`, the table below and the Git history). Reproduce a row from a clean checkout of
that commit; rerun the test suite at the latest commit for the current state.

## Ran and passed

| Check | Command | Result |
| --- | --- | --- |
| Studio test suite (installer, catalog, records, runtime adapter, evaluator, templates, end-to-end CLI) | `python3 .migration/scripts/migration.py test` | 91/91 pass on Python 3.14 and 3.10 (2026-11-30); CI green on Linux and macOS |
| Clean-checkout install, host setup/status/test, refused re-install, update | `test_cli.CliTest` (part of the suite) | pass |
| Records pipeline on the catalog legacy app: install → setup → discover → baseline → plan → status → release-gate | `test_cli.CliTest.test_records_pipeline_on_the_catalog_fixture` | pass: 2 features (`GET /api/items`, `pages/index.js`), 2 unknowns flagged for analyst review, 4 contracts proposed, progress 0/2, release gate refuses |
| Configuration, skills, records | `migration.py validate` | pass |
| Live model catalog validation | `migration.py validate --online` | pass; six Codex roles resolved via `codex app-server model/list` |
| Offline evaluation | `migration.py eval --offline` | 11/11 cases accept the reference and reject the regression |
| Live Orca smoke test (P-1) | `migration.py install` into a fixture, `start` (real Claude director), brief limited to one dispatch | pass: Run `run_39e8c508097a` created and bound; 10 contracts registered as native tasks with dependencies; one QA worker dispatched into its own Orca worktree, wrote 30 characterization tests only in its authorized path (re-run independently: 30/30); `resume` reported `needs_acceptance`, no drift, no pending receipt. Finding F-11: Orca did not wake the idle chat director on `worker_done`; a direct mail did |
| Discovery on a real four-repository app (Express + Socket.IO, two Next.js apps, Expo) | `migration.py discover` on a squashed-subtree workspace of the four repos | 174 features; 100 of 101 Express routes resolved to their real URL through `app.use` mounts; unknowns cut from 384 to 14 (realtime, background jobs, navigation, CI, and one router imported but never mounted — a real dead endpoint in that app); 369 files listed as supporting code |
| Loopback pilot | `python3 evals/runner/pilot.py --browser <chromium>` | pass: 5 API contract cases, 5 Chromium journeys, wasm32 shared-core check, 11 PostgreSQL parity cases on podman 6.2.1 with `postgres` 17.12 pinned by digest (`evals/results/pilot-2026-11-28-postgres.json`); rerun 2026-11-30 after F-8 (no proxy, no redirects, type-exact comparison): 5 API, 5 browser and 14 database cases, all four measured platforms passed (`evals/results/pilot-2026-11-30.json`) |
| PostgreSQL cases detect divergence | Replacement mutated to `ORDER BY name COLLATE "C"` (byte order), pilot rerun, mutation reverted | pilot fails at `page-1` (`Málaga map` sorted before `apple crate`) |
| Tool report | `migration.py doctor --scope studio --scope backend --scope web-csr` | ran; reports `trunk` and `wasm32-unknown-unknown` missing on this host |
| GitHub Actions CI | `.github/workflows/ci.yml` on every push to `main` and every pull request | pass at `dc68d19` (`main`, 2026-11-30): test suite, `validate`, `eval --offline` and `doctor --scope backend` on `ubuntu-latest` and `macos-latest` with Python 3.10 and 3.13; loopback pilot on `ubuntu-latest` with PostgreSQL in Docker and the wasm32 shared core required |

Adverse and recovery cases covered by the suite include: interrupted install and resume, local edits and damaged
markers, symlinks and wrong roots, lost Orca run receipts, unknown mutations not repeated, overlapping write scopes,
repeated dispatch, unaccepted prerequisites, base drift, lost and unmanaged workers, director identity and adoption,
self-review, changed evidence, stale SHAs, dirty trees, removed or downgraded parity pairs, task-graph cycles,
unapproved spending in live evaluations and critical failures that must not be averaged away.

## Red-team campaign on the studio (R-16)

Each finding was proved with an exploit test that failed before the fix and passes after it; the tests stay in the
suite as regressions. Attacker for RT-S1 and RT-S6…RT-S10: Claude; RT-S2…RT-S5: Codex. Claude also wrote much of the
code it attacked, so those parts lack an independent attacker (owner decision O-8 stopped the second agent).

| ID | Severity | Finding | Status |
| --- | --- | --- | --- |
| RT-S1 | High | Acceptance identities were self-declared; a worker could accept its own work | Fixed (`f56c736`, hardened later) |
| RT-S2 | High | Current Run misread from Orca, so a session could bind a second Run | Fixed (`de45ebe`) |
| RT-S3 | Medium | Native task dependencies misparsed; every task looked changed | Fixed (`de45ebe`) |
| RT-S4 | High | A linked worktree could start a second director on the same Run | Fixed (`de45ebe`) |
| RT-S5 | Medium | Records-only commits blocked every dispatch | Fixed (`de45ebe`) |
| RT-S6 | Medium | Code under nested `build/`, `vendor/`, `dist/`, `.github/` vanished from discovery | Fixed (`81ca6b5`) |
| RT-S7 | High | Parity reviews trusted self-declared reviewers | Fixed (`fe37cc9`): bound to the Orca-verified acceptance |
| RT-S8 | Medium | Control and invisible Unicode characters in file names reached records and blocked discovery | Fixed (`af4be81`, `6e89448`) |
| RT-S9 | High | Owner approvals were files any agent could write; Orca gates are CLI-resolvable | Fixed: decisions need a commit signed by a key in `owner/allowed_signers`, itself changed only by trusted keys (trust on first use; see SECURITY.md) |
| RT-S10 | Medium | Duplicate JSON keys let a record read differently to humans and to the gate | Fixed (`6e89448`) |

Surfaces attacked with no finding: installer paths, symlinks and journal replay; pinned pack downloads (no redirects,
size cap, checksums); evidence capture (output hashed, never stored); live-evaluation receipt parsing.

## Not run — not claimed

| Check | Why |
| --- | --- |
| Live Orca: acceptance, integration and multi-worker concurrency | The smoke test dispatched one worker and stopped before review, acceptance and integration (brief scope). |
| iOS (Xcode, simulator, UniFFI Swift bindings) | Xcode is unavailable on Linux. |
| Android (Gradle, emulator, Kotlin bindings) | Android SDK/NDK paths not configured on this host. |
| WASM CSR app build | The shared core compiles for wasm32 (measured); no Leptos CSR app exists in the fixture and Trunk is not installed. |
| Live model evaluations (`eval --live`) | Opt-in and budgeted; no budget approved. No benchmark results are claimed. |
| macOS beyond CI, and Windows | No macOS or Windows host is available. On macOS only the CI studio checks run (no pilot, no live Orca); Windows has no CI job and is untested. |

## Known limitations

- Skills, workflows, roles and protocols follow the specification's structure, enforced by `test_catalog.py`,
  `test_workflows.py` and `test_roles_protocols.py`. A live director has exercised them only as far as the smoke
  test went (Run binding, task graph, one QA dispatch); review, acceptance, integration and release guidance has not
  run live.
- The pilot's browser step needs a Chromium matching playwright-core 1.65.1 or an explicit `--browser` path.
- PostgreSQL parity covers one CRUD slice (list, create, batch). It does not cover schema migrations, concurrent
  transactions or isolation levels; with no podman or docker the pilot reports `postgresql: unmeasured`.
- The first source profile (React Native/Expo, Express, Next.js) is the only one; other stacks are reported as
  unsupported rather than converted.
- Three external packs are pinned and were installed for real with checksum verification; other candidates are
  reviewed but not pinned (see `.migration/integrations/skill-packs/README.md`).
