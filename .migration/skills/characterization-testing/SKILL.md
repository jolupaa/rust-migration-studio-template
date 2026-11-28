---
name: characterization-testing
description: Capture observable legacy behavior as executable, deterministic baseline tests before any replacement exists. Use when a specified feature needs baseline evidence; not for testing the Rust implementation or for visual comparison.
---

# Characterization testing

## Required inputs

- An accepted feature specification and its `BASE-<FEATURE>` task contract with authorized test paths.
- The pinned legacy SHA and an isolated environment able to run the legacy build.
- Synthetic fixtures; a frozen clock and deterministic seeds where behavior depends on them.

## Procedure

1. Build and start the legacy application at the pinned SHA in an isolated environment. Record tool versions.
2. Write tests in the contract's authorized paths (for example `tests/characterization/<FEATURE>/`) for every
   specified statement: success, validation failures, permissions, side effects, pagination, ordering,
   concurrency and reconnect behavior, and boundary values.
3. Assert on observable outputs (status, body, headers, events, stored rows), normalized only by rules written
   next to the test (for example generated IDs or timestamps). Never snapshot uncontrolled output.
4. Run the suite against the legacy build until it is stable across repeated runs.
5. Mark tests that expose a known legacy defect as such, linked to the specification; do not "fix" the expectation
   silently.
6. Capture the result with `migration.py evidence <feature> <platform> --kind baseline --test <ID>
   --tool-version <v> -- <command>` so the receipt stores the command, exit code and checksum.
7. Return the commit SHA, test count, commands, exit codes and evidence paths for independent review.

## Constraints

- Legacy source stays read-only; tests live outside it unless the contract says otherwise.
- Synthetic data only; no production endpoints, credentials or real user content.
- A test adapted to a new language or framework must keep its meaningful assertions.
- Missing baseline coverage is reported as a gap, never as a pass.

## Completion

Every statement in the specification has a passing baseline test with a receipt, or an owner-accepted limitation is
recorded (Gate B). An independent reviewer has replayed the suite.

## Does not apply

- Comparing legacy against the replacement: use `functional-parity-testing`.
- Screenshots and interaction states: use `visual-parity-testing`.
