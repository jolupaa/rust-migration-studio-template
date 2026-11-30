# Verification and review

## Rules

Prepare agreed, executable characterization before implementation. Exercise externally visible interfaces with isolated equivalent fixtures. Use stable IDs, actual exit codes and explicit skipped/blocked states.

Obtain independent specification and code review. Sensitive auth or data changes also require an independent security review. Re-run failed assertions after fixing their cause. Scope deviations and declined coverage require recorded decisions.

A compiled target or completed Orca worker is implementation evidence only. Require exact integrated-commit evidence, accepted review and resolved release-blocking findings to mark parity.

## Enforced by

- `runtime.accept` and `record_gate.review` require a reviewer distinct from the implementer and, where required, a separate security review.
- `migration.py release-gate` counts only pairs verified at the integrated commit; compiled targets or finished workers never count (`test_records.py`).
