---
name: express-to-axum
description: Migrate a scoped Express.js module (router, middleware, controllers, services) to idiomatic Axum while preserving observable API behavior. Use for Express routes, middleware and service code under an approved task contract; not for unrelated Rust development or front-end work.
---

# Express to Axum

## Required inputs

- An approved task contract with authorized paths, the legacy source SHA and the base integration SHA.
- The module specification, API contract and a passing characterization suite.
- The target conventions in `.migration/profiles/target/rust-native-leptos.json`.

## Procedure

1. Trace the legacy module: mount prefix, middleware order (auth, validation, body parsers and limits, rate limits,
   error handlers), controllers, services and database calls. Note where async errors are caught.
2. List permissions, validation rules, side effects, status codes and error bodies per route; confirm the
   characterization suite covers them, or request the missing tests before writing code.
3. Map constructs: router → `axum::Router` with nested routers; middleware → Tower layers in the same order, with
   authorization as explicit extractors; JS validation → Serde types plus typed validation that emits the legacy
   error shape; services → modules with typed errors; DB access → SQLx (see `database-compatibility`).
4. Implement handlers, services and repositories inside the authorized paths only. Keep credentials, SQLx and
   privileged logic in the server crate, never in shared client crates.
5. Map errors to the legacy status and body through one error type; preserve the order in which validation and
   authorization failures are reported.
6. Run `cargo fmt --check`, `cargo clippy -p <crate> --all-targets -- -D warnings`, `cargo test -p <crate>` and
   the differential tests from `api-contract-preservation` against isolated equivalent fixtures.
7. Record commands, exit codes, test counts, changed files, limitations and the implementation SHA, and submit for
   independent specification and security review.

## Constraints

- Do not silently change contracts, authorization, schema or token lifecycle.
- No placeholder handlers, `todo!()`, `unimplemented!()` or unapproved `unsafe`.
- Keep the Express path routable until staging validation and owner approval.
- Mark missing evidence as blocked or unverified, never as passed.

## Completion

Ready for review when scoped checks and differential tests pass with receipts. Verified only after the independent
review and post-integration checks succeed (`migration-completion-gate`).

## Does not apply

- Contract comparison mechanics: `api-contract-preservation`. Database semantics: `database-compatibility`.
- Socket.IO or WebSocket servers: `realtime-compatibility`.
- Next.js API routes that belong to the web tier: decide placement with the director first.
