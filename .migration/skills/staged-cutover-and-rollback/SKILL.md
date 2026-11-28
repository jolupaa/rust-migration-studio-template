---
name: staged-cutover-and-rollback
description: Plan and rehearse coexistence, staged traffic routing, monitoring and rollback for moving users from the legacy system to the replacement. Use when a verified slice approaches staging or release; not for executing production deployment without owner approval.
---

# Staged cutover and rollback

## Required inputs

- Verified features at the integrated commit and the passing `migration.py release-gate` report.
- Deployed client versions and their support window; database change plan from `database-compatibility`.
- The owner's approved release scope and the people authorized to stop a rollout.

## Procedure

1. Design coexistence: route selected modules or users to the replacement (reverse proxy rules, feature flags) while
   the legacy path stays available.
2. Keep installed mobile versions working for the agreed window; app-store rollouts cannot be reversed instantly.
3. Sequence schema changes expand/contract; take a backup and rehearse a restore in staging, measuring duration.
4. Avoid dual writes unless a designed reconciliation and idempotency mechanism exists.
5. Define monitoring, canary scope, success criteria, rollback triggers and owners in
   `migration-project/release/cutover-plan.md`.
6. Write `release/rollback-plan.md` and rehearse it in staging: switch traffic back, restore data if needed, and
   confirm clients recover.
7. Run staging smoke, differential, security, performance and platform tests; complete
   `.migration/templates/release-checklist.md`.
8. Prepare the artifacts and stop. Production cutover, store submission and legacy removal each need their own
   recorded owner decision.

## Constraints

- Never deploy to production, publish, delete legacy code or change production data without explicit approval.
- If rollback cannot be made safe, stop and request an approved alternative.
- Retire legacy only after the compatibility period and a successful recovery rehearsal.

## Completion

Cutover and rollback plans are rehearsed in staging with evidence, the release checklist is complete, and the owner
has the decision to make (Gate I).

## Does not apply

- Deciding whether features are verified: `migration-completion-gate`.
- Schema mechanics: `database-compatibility`.
