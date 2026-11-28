# Evidence custody

## Rules

Identify the tested feature/platform, source SHA, integrated target SHA, fixture version, tool/version, exact argv, exit code and expected check IDs. Retain sanitized summaries or a checked reference and retention policy.

Keep raw logs/screenshots with private data outside Git. Capture checksums at collection. Verify the same bytes at review time and preserve both failed and successful test histories.

An independent reviewer reproduces material checks and records the commit. Reopen rows when integration changes the tested code. Label mocks, skipped platforms and inference explicitly.

## Enforced by

- `migration.py evidence` (`record_gate.capture`) runs the explicit argv, stores exit code, tool version and checksum; failures persist.
- `runtime.acceptance` re-hashes every artifact at dispatch time; changed or failed evidence blocks dependents (`test_runtime.py`, `test_records.py`).
