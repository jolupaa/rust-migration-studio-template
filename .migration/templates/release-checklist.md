# Release checklist

Preparing a release and deploying it are separate approvals. This checklist prepares; it never deploys.

- [ ] `migration.py release-gate` passes at the integrated commit `REPLACE_WITH_TARGET_SHA`.
- [ ] Every required feature/platform pair is verified, or the owner has redefined scope in a decision record.
- [ ] No unresolved critical or high findings, and no open critical security or data-integrity issue.
- [ ] Backups are taken and a restoration has been rehearsed in staging.
- [ ] The rollback plan is rehearsed, including routing back to the legacy path.
- [ ] Installed mobile versions remain compatible for the agreed support window.
- [ ] Schema changes are additive (expand/contract); duration and locks are measured.
- [ ] Monitoring, canary scope, success criteria, rollback triggers and owners are recorded in `release/cutover-plan.md`.
- [ ] Owner approval for deployment is recorded (date, scope, approver).
- [ ] Owner approval for legacy removal is recorded separately, after the compatibility period.
