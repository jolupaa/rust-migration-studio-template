# Verification report — studio 0.1.0 (pre-release)

Recorded 2026-11-28 on Linux x86_64 (CachyOS), Orca 1.4.278, Codex CLI 0.172.0, Claude Code 2.1.332,
rustc/cargo 1.99.1, Node 26.8.1, Python 3.14.10 and 3.10. Reproduce each row from a clean checkout of the
commit that adds this file.

## Ran and passed

| Check | Command | Result |
| --- | --- | --- |
| Studio test suite (installer, catalog, records, runtime adapter, evaluator, templates, end-to-end CLI) | `python3 .migration/scripts/migration.py test` | 46/46 pass on Python 3.14 and 3.10 |
| Clean-checkout install, host setup/status/test, refused re-install, update | `test_cli.CliTest` (part of the suite) | pass |
| Configuration, skills, records | `migration.py validate` | pass |
| Live model catalog validation | `migration.py validate --online` | pass; six Codex roles resolved via `codex app-server model/list` |
| Offline evaluation | `migration.py eval --offline` | 10/10 cases accept the reference and reject the regression |
| Loopback pilot | `python3 evals/runner/pilot.py --browser <chromium>` | pass: 5 API contract cases, 5 Chromium journeys (`evals/results/pilot-2026-11-28.json`) |
| Tool report | `migration.py doctor --scope studio --scope backend --scope web-csr` | ran; reports `trunk` and `wasm32-unknown-unknown` missing on this host |

Adverse and recovery cases covered by the suite include: interrupted install and resume, local edits and damaged
markers, symlinks and wrong roots, lost Orca run receipts, unknown mutations not repeated, overlapping write scopes,
repeated dispatch, unaccepted prerequisites, base drift, lost and unmanaged workers, director identity and adoption,
self-review, changed evidence, stale SHAs, dirty trees, removed or downgraded parity pairs, task-graph cycles,
unapproved spending in live evaluations and critical failures that must not be averaged away.

## Not run — not claimed

| Check | Why |
| --- | --- |
| Live Orca worker dispatch end to end | Starts real agents and spends model usage; needs owner approval. The adapter is tested against a double of Orca 1.4.278. |
| iOS (Xcode, simulator, UniFFI Swift bindings) | Xcode is unavailable on Linux. |
| Android (Gradle, emulator, Kotlin bindings) | Android SDK/NDK paths not configured on this host. |
| WASM CSR build | `wasm32-unknown-unknown` target and Trunk not installed. |
| PostgreSQL parity | The pilot fixture uses in-memory data; no database container was started. |
| Live model evaluations (`eval --live`) | Opt-in and budgeted; no budget approved. No benchmark results are claimed. |
| GitHub Actions workflow | Written (`.github/workflows/ci.yml`) but not yet run on GitHub. |
| macOS and Windows hosts | Not available. CI covers macOS once pushed; Windows is untested. |

## Known limitations

- The 19 first-party skills (~100 words each) and 11 workflows (~50 words each) are stubs: present, discoverable
  and validated for frontmatter, but without the full procedure/constraints/completion structure the specification
  requires. Tracked as R-01 and R-02.
- The pilot's browser step needs a Chromium matching playwright-core 1.65.1 or an explicit `--browser` path.
- The first source profile (React Native/Expo, Express, Next.js) is the only one; other stacks are reported as
  unsupported rather than converted.
- Only one optional external skill pack is pinned; the other candidates in the specification are unevaluated.
