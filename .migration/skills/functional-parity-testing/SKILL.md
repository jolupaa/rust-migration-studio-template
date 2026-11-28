---
name: functional-parity-testing
description: Run differential tests that drive the legacy and replacement systems with the same controlled inputs and compare observable outcomes, producing evidence for the parity matrix. Use when an implementation is ready for verification; not for establishing the legacy baseline alone.
---

# Functional parity testing

## Required inputs

- A passing characterization suite and the feature specification.
- Legacy build at the source SHA and replacement build at the implementation SHA, each in an isolated environment.
- Identical synthetic fixtures, frozen clocks and deterministic seeds for both.

## Procedure

1. Start both systems with equivalent state; record versions, commits and configuration.
2. Drive both with the same inputs: API requests, user journeys, events and background-job triggers, including
   every negative, permission and boundary case from the specification.
3. Compare observable outcomes: responses, rendered state, emitted events, stored data and side effects. Apply only
   the normalization rules written in the test (generated IDs, timestamps).
4. Classify each difference: regression, known legacy defect with an approved behavior change, or test artifact.
   Only an approved decision record turns a difference into an accepted deviation.
5. Repeat runs to detect flakiness; a flaky comparison is a failure until explained.
6. Record each feature/platform result with `migration.py evidence <feature> <platform> --kind target --test <id>
   --tool-version <v> -- <command>`.
7. Hand the receipts, comparison and classification to the independent reviewer.

## Constraints

- Keep evaluator-owned assertions outside the implementer's write scope; implementers may not edit expected results.
- Never compare against production or real user data.
- A skipped, mocked or partially run comparison is not evidence.

## Completion

Each required feature/platform pair in scope has a passing differential receipt at the implementation SHA, or a
recorded failure or blocker; the parity matrix is updated after integration.

## Does not apply

- Legacy-only baselines: `characterization-testing`. Screenshots and interaction states: `visual-parity-testing`.
