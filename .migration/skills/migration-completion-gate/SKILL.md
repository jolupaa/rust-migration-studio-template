---
name: migration-completion-gate
description: Decide whether a migration task, feature or release may be called done, using recorded evidence, independent review and the parity matrix. Use when about to mark anything verified or propose a release; not for producing the evidence itself.
---

# Migration completion gate

## Required inputs

- The task contract, the integrated commit SHA and the acceptance report (`.migration/templates/verification-report.md`).
- Evidence receipts in `migration-project/` and the parity matrix.
- Open findings and decision records.

## Procedure

1. Confirm the work is integrated: the target commit equals the recorded integrated commit and the tree is clean.
2. Check every required check in the contract ran with exit code 0 and that its receipt checksum still matches.
3. Confirm the reviewer is a different session from the implementer, and that a separate security review exists
   for auth, permissions, secrets or data changes.
4. Confirm no unresolved critical or high finding applies, unless an owner decision explicitly accepts it without
   hiding a failure.
5. Search the diff for placeholders, hidden TODOs, skipped assertions, mock-only paths and unapproved contract
   changes.
6. Record acceptance with `migration.py accept <task> <report.json>`; the adapter re-verifies the evidence hashes.
7. Update the parity matrix for the integrated commit and run `migration.py status`.
8. For a release, run `migration.py release-gate`; all required pairs must be verified or the owner must have
   redefined scope in a decision record.

## Constraints

- Compilation, generated code or a self-assessment is never completion evidence.
- Never weaken a threshold, delete a failing pair or relabel `blocked` as `not_applicable` to pass a gate.
- A dependency change invalidates downstream acceptances; reopen them.

## Completion

The gate result (accepted, changes requested or blocked) is recorded with its reasons, and the parity matrix and
status reflect the integrated commit.

## Does not apply

- Writing tests or collecting evidence: use the testing skills.
- Executing deployment: production cutover needs a separate owner approval (`staged-cutover-and-rollback`).
