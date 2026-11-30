# Evaluations

Deterministic harness tests and controlled agent evaluations are separate.

- `cases/` — eleven offline cases (Express auth, CRUD + PostgreSQL, realtime, Next admin, React Native, WASM dependency,
  interrupted run, installer conflict, adversarial record, full-stack catalog, and `redteam-planted`: five planted
  vulnerabilities, a safe decoy and a canary secret the red team must locate without copying). Each has a reference answer that must
  pass and a regression that must fail.
- `fixtures/` — synthetic inputs. `fixtures/catalog/` is a small legacy Express + Next app and its Axum + Leptos SSR
  replacement used by the pilot. Fixtures are not migrated products.
- `runner/evaluate.py` — `--offline` self-test of every case; `--live` runs budgeted model comparisons and refuses to
  start without `--approve-model-runs` and an explicit budget. Critical failures are hard failures, never averaged.
- `runner/pilot.py` — starts both catalog apps on loopback and compares five API contract cases and five browser
  journeys (`runner/browser.mjs`, Playwright). With podman or docker it also starts a disposable PostgreSQL 17.12
  (pinned by digest, loopback only, random password, removed afterwards), seeds one database per app from
  `fixtures/catalog/db/schema.sql` and runs fourteen database cases against both: collation order, null versus
  omitted fields, offset pagination, page validation, unique-constraint errors, a batch transaction that must roll back
  whole, identity values consumed by failed inserts, JSON media types and trailing-slash URLs. An executed check failure exits nonzero. A missing engine or WASM target is reported as `unmeasured`.
  Use `--require-platform postgresql --require-platform wasm32-shared-core` to make either missing capability fail the run, as CI does.
  The pilot selects a local container engine and passes only its disposable database URLs to the apps.
- `results/` — recorded runs with commit, toolchain and command.

```bash
python3 .migration/scripts/migration.py eval --offline
(cd evals/fixtures/catalog/legacy && npm ci && npm run build)
(cd evals/fixtures/catalog/replacement && cargo build --locked)
(cd evals/runner && npm ci)
python3 evals/runner/pilot.py [--browser /path/to/chromium] [--container-engine podman|docker]
```

No live model comparison has been run yet, so no benchmark results are claimed.
