# Migrate Express to Axum

## Roles

Rust engineer (Axum, SQLx, realtime specialties); QA; security reviewer.

## Inputs

- A backend contract with authorized paths, the module specification, API contract and characterization suite.

## Steps

1. Rust engineer (`express-to-axum`): inspect routes and middleware order, extract request/response semantics and
   authorization rules, and confirm characterization covers them.
2. Implement handlers, services and repositories; data access per `database-compatibility`; realtime per
   `realtime-compatibility`.
3. Run scoped `cargo fmt`, `clippy -D warnings`, `cargo test` and differential API tests
   (`api-contract-preservation`) against isolated equivalent data; record each with `python .migration/scripts/migration.py evidence …`.
4. Security reviewer (`security-regression-audit`) for auth, roles, sessions, secrets or data changes.
5. Keep the Express path routable; route modules to Axum only after staging validation and owner approval.
6. Director: `python .migration/scripts/migration.py accept <task> <report.json>` after the independent review.

## Gate

**Gate D:** scoped build and tests pass, contract and database parity are established, security reviews are complete, and rollback remains feasible.
