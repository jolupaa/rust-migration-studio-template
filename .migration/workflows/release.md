# Staged release and rollback

## Roles

Release engineer; director; owner for every production decision.

## Inputs

- Verified features at the integrated commit; deployed client versions; the database change plan.

## Steps

1. Director: `python .migration/scripts/migration.py release-gate` — all required pairs verified, or the owner redefined scope in a decision record.
2. Release engineer (`staged-cutover-and-rollback`): plan coexistence and routing; keep installed mobile versions
   compatible; schema changes expand/contract; back up and rehearse restoration.
3. Run staging smoke, differential, security, performance and platform tests; record with `python .migration/scripts/migration.py evidence …`.
4. Write and rehearse `release/cutover-plan.md` and `release/rollback-plan.md`; complete
   `.migration/templates/release-checklist.md`.
5. Stop and present the decision. Cutover, production data changes, store submission, publishing and legacy removal
   each need a separate recorded owner approval.

## Gate

**Gate I:** staging validation and the rollback rehearsal pass, the checklist is complete, and the owner has decided. If rollback cannot be made safe, stop and obtain an approved alternative.
