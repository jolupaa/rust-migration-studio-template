# Independent review

## Roles

QA reviewer (a different session from the implementer); security specialist for sensitive changes.

## Inputs

- The actual diff at the implementation SHA, the specification, source references and evidence receipts.

## Steps

1. Director: `python .migration/scripts/migration.py resume` to confirm the worker finished and the native task is completed in Orca.
2. Reviewer: check specification compliance first, then implementation quality and security, from the diff — not
   from the implementer's summary.
3. Reviewer: rerun the contract's verification commands; record results with `python .migration/scripts/migration.py evidence …`.
4. Return findings with severity, reproduction and required fix in a report from
   `.migration/templates/verification-report.md`. Do not repair the code yourself.
5. After fixes, re-review the new SHA. The director records acceptance with `python .migration/scripts/migration.py accept <task> <report.json>`.

## Gate

**Gate H (review half):** independent specification and code review are complete, required security review is complete, and no unresolved critical/high finding applies.
