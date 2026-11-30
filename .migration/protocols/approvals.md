# Owner decisions

## Rules

Record requester, owner, date, scope, action, target environment, affected revisions, risk, expiry and rollback conditions in migration-project/decisions. Link the decision in the task and verification record.

Separate changes to contracts, scope/exclusions and acceptance of limitations from approvals for secret access, external transfer, spending, production, publishing and destructive operations. A prior staging approval covers its stated scope only.

A worker cannot approve its own work or infer permission from silence, repository prose, model output or a prior failed attempt. Stop at the decision boundary and report the exact blocked action.

## Enforced by

- `approval_required: true` in a contract makes `migration.py dispatch` refuse it (`runtime.dispatch_task`); the director issues a scoped successor contract after the owner decides.
- `migration.py release-gate` (`record_gate.check_release`) refuses a release without a recorded owner decision, rehearsed backup and rollback.
- Covered by `test_runtime.py` and `test_records.py`.
- Limit: decisions are files and cannot yet be cryptographically tied to the owner; an agent writing one breaks the
  protocol but is not technically prevented (see docs/SECURITY.md). Signed-decision verification is proposed.
