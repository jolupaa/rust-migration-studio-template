# Migrate one feature as a vertical slice

## Roles

Director; rust and client engineers per boundary; QA.

## Inputs

- An accepted specification, baseline evidence, the parity rows for the feature, and a contract per boundary.

## Steps

1. Director: split the feature into contracts per boundary (backend, shared core, web, iOS, Android) with disjoint
   scopes and explicit dependencies; dispatch ready ones with `python .migration/scripts/migration.py dispatch <task>`.
2. Shared logic (`shared-rust-core`): DTOs, validation, networking, mapping and state machines in portable crates,
   with platform adapters for storage, transport and lifecycle.
3. Bindings (`uniffi-integration`): regenerate Swift/Kotlin bindings reproducibly; build required targets; run
   native smoke tests. Browser crates pass `rust-wasm-compatibility`.
4. Each boundary follows its own workflow: `migrate-backend`, `migrate-web`, `migrate-mobile`.
5. QA (`functional-parity-testing`): differential results per platform, recorded with `python .migration/scripts/migration.py evidence …`.
6. Implementation SHAs go to independent review (`review` workflow) before integration.

## Gate

**Gate E:** required target builds and binding smoke tests pass, or unavailable targets are explicitly blocked; no server-only dependency leaks into browser bundles.
