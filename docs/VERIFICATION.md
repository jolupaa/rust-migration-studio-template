# Verification

Each required feature/platform pair is a separate parity-matrix entry. Progress is verified required pairs at the
integrated commit divided by all required pairs; blocked pairs and approved exclusions are reported separately.

The records layer rejects: missing or changed evidence, a failed exit code, stale source or target SHAs, a dirty tree,
invalid statuses, deleted, duplicated or downgraded pairs, self-review, a missing security review where required,
and an empty or unrehearsed release.

Evidence is captured with `migration.py evidence <feature> <platform> --kind baseline|target --test <id>
--tool-version <v> -- <argv…>`, which runs the explicit command and stores a sanitized receipt with its exit code and
checksum. A skipped or mock-only check is never evidence.

Studio self-checks:

```bash
python3 .migration/scripts/migration.py test           # unit and end-to-end tests of the studio itself
python3 .migration/scripts/migration.py eval --offline  # every case accepts its reference and rejects its regression
python3 evals/runner/pilot.py                           # live legacy/replacement comparison (see evals/README.md)
```

`docs/VERIFICATION_REPORT.md` records what has actually been run, and what has not.
