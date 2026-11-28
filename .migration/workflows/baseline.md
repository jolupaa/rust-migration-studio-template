# Establish the legacy baseline and characterization

## Roles

QA (characterization), analyst (review), director.

## Inputs

- Gate A inventory, feature specifications, the pinned source SHA.
- An isolated environment that can build and run the legacy application with synthetic fixtures.

## Steps

1. QA: build and start the legacy application at the pinned SHA in isolation; record toolchain versions and
   configuration shape (names, not secret values). Capture representative journeys without production data.
2. Director: `python .migration/scripts/migration.py baseline` freezes the source SHA, lockfiles, toolchain and required feature/platform pairs.
3. Director: `python .migration/scripts/migration.py plan` proposes a `BASE-<feature>` characterization contract and a `REVIEW-<feature>` review contract
   per feature; dispatch them with `python .migration/scripts/migration.py dispatch BASE-<feature>`.
4. QA (`characterization-testing`): write deterministic tests for success, failure, permissions, side effects,
   pagination, ordering, concurrency and reconnect behavior; record each run with
   `python .migration/scripts/migration.py evidence <feature> <platform> --kind baseline --test <id> --tool-version <v> -- <command>`.
5. QA: separate known legacy defects from expected behavior; a fix needs a behavior-change decision record.
6. Analyst: review the characterization against the specification (`REVIEW-<feature>`); the director records the
   acceptance with `python .migration/scripts/migration.py accept REVIEW-<feature> <report.json>`.

## Gate

**Gate A (complete):** the baseline is reproducible to the extent the environment allows.
**Gate B:** each feature has an agreed specification and baseline evidence, or the owner has accepted the missing evidence as a limitation. Missing coverage is never a parity pass.
