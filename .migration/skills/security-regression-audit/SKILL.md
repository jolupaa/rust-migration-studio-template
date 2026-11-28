---
name: security-regression-audit
description: Perform an independent defensive review of authorization, sessions, credentials and data visibility in a migrated feature.
---

# Security regression audit

Use the approved role/resource matrix and synthetic accounts. Read the actual diff and trace resource authorization, session rotation/revocation, cookie attributes, CSRF handling and allowed origins as applicable.

Verify existing negative permission assertions, safe error handling, token storage, log redaction and server/browser boundaries. Review dependency and unsafe-code changes. Keep test data local and synthetic.

Report severity, affected requirement, evidence and remediation. Record reviewer identity and commit. Re-review the fixed SHA before acceptance.

Use within the assigned scope. Apply the host instructions and the studio evidence and approval protocols.
