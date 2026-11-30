# Installed-host catalog review

The measured run in `catalog-records-2026-11-29.json` verifies one backend pair through the installed studio's normal evidence and status commands. The fixed evaluator sends five requests to the running legacy Express service and the integrated Axum service. Each application builds from its own committed sources and lockfile. The report retains both receipts, their digests, the reviewed task, independent reviewer and gate result. The other four discovered pairs remain pending.

## Repeat the measurement

Use Python 3, Git, Node/npm and Rust/Cargo on Linux. Populate trusted local npm and Cargo caches for the fixture locks before the offline run. For a cold machine with authorized public package downloads, run `npm ci` in `evals/fixtures/catalog/legacy` and `cargo fetch --locked` in `evals/fixtures/catalog/replacement`. Reuse of a trusted `CARGO_TARGET_DIR` is optional. Cargo still builds the selected crate against the copied sources.

From a committed template checkout, run the command below with a **new directory** whose parent exists. The runner creates a new Git host, installs the committed studio release, freezes the contract, captures clean-source evidence, integrates the fixture replacement, captures target evidence and writes a pending review.

```sh
python3 evals/runner/catalog_records.py prepare ../catalog-proof
```

The pending review is `migration-project/reports/catalog-review.json`. An independent reviewer inspects the implementation, specification, evidence and required commands at the listed SHAs. If accepted, the reviewer records their identities, findings and decision and marks only the matching row in `migration-project/parity-matrix.json` verified. In the host repository, run `python3 .migration/scripts/migration.py status` and `python3 .migration/scripts/migration.py release-gate`. The retained run produced `1/5` verified and the release gate returned exit code 1. Each fresh host has its own Git revisions, timestamps and independent review.
