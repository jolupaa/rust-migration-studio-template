# Integrate accepted work

## Roles

Director (or a scoped integration task).

## Inputs

- Accepted tasks with their implementation SHAs; the current integration branch HEAD.

## Steps

1. Director: check for drift — the contract's base SHA against the integration HEAD; resolve conflicts or create a
   scoped integration task.
2. Merge the accepted branch locally; regenerate bindings and contracts when they are affected.
3. Rerun the affected tests and parity checks at the integrated commit; record with `python .migration/scripts/migration.py evidence …`.
4. Update the parity matrix for the integrated commit and run `python .migration/scripts/migration.py status`; a change that invalidates a verified
   feature reopens it.
5. Run `python .migration/scripts/migration.py resume` to confirm no lost workers or stale acceptances remain.

## Gate

**Gate H (complete):** the integrated commit is revalidated and the parity matrix reflects it; thresholds were not weakened to make CI green.
