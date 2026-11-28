---
name: database-compatibility
description: Preserve application data, constraints, transactions and upgrade/rollback compatibility.
---

# Database compatibility

Inventory schema, indexes, triggers, isolation, sequence ownership, nullability and physical migration order. Use disposable seeded databases and sanitized boundary values.

Compare observable results and database state under duplicate, failed and concurrent writes. Exercise timestamp/timezone and numeric round trips. Estimate lock duration and prefer additive migrations compatible with old clients.

Rehearse backup and restore on disposable data, record checksums and verify both versions can read the restored state. Production data changes require a separate approval.

Use within the assigned scope. Apply the host instructions and the studio evidence and approval protocols.
