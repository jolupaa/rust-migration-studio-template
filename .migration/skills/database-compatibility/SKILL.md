---
name: database-compatibility
description: Preserve data, schema, query and transaction semantics when moving data access to SQLx, and plan safe expand/contract schema changes. Use when a migration touches queries, transactions, constraints or migrations; not for HTTP contract comparison.
---

# Database compatibility

## Required inputs

- The current schema and migration history at the pinned SHA (`migration-project/inventory/database.md`).
- The queries, ORM models and transactions used by the scoped feature.
- A disposable database (container or local instance) loaded with synthetic fixtures.

## Procedure

1. Inventory tables, columns, types, defaults, nullability, indexes, constraints, triggers, sequences and
   extensions. Record collation and time-zone settings.
2. For each legacy query or ORM call, record the effective SQL, isolation level, locking, ordering and how
   errors (unique violations, foreign keys, serialization failures) surface to the API.
3. Implement the Rust access with SQLx using the same schema. Prefer compile-time checked queries; match
   transaction boundaries and isolation explicitly.
4. Check type mappings: `numeric` precision and rounding, `bigint` beyond 2^53, `timestamp` vs `timestamptz`, JSON
   columns, arrays, enums, empty string versus NULL, and Unicode.
5. Run the same operations through legacy and Rust paths against identical disposable databases and compare rows,
   ordering, pagination and error mapping.
6. Schema changes are additive first (expand/contract): add, backfill, dual-read, switch, and only later remove.
   Measure migration duration and lock impact on a realistic synthetic volume.
7. Record a backup and restore rehearsal for any migration that changes data, and attach evidence.

## Constraints

- Keep the existing database and schema initially; do not replace the engine to match the default profile.
- No destructive change, production access or real data without an owner decision.
- No dual writes without a designed reconciliation and idempotency mechanism.

## Completion

Query and transaction parity is shown with receipts, schema changes are additive with measured duration, and a
restore rehearsal exists for data changes (inputs to Gate D and Gate I).

## Does not apply

- HTTP-level comparison: `api-contract-preservation`.
- Release sequencing and traffic switch: `staged-cutover-and-rollback`.
