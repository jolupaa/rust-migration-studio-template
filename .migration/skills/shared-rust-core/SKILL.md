---
name: shared-rust-core
description: Extract genuinely shared client logic (DTOs, validation, networking, mapping, sync state machines) into portable Rust crates with platform adapters at the edges. Use when several clients need the same behavior; not for server-only code or for forcing platform-specific UI logic into Rust.
---

# Shared Rust core

## Required inputs

- Specifications of the behavior the web, iOS and Android clients share, and their legacy implementations.
- The target workspace layout (`crates/domain`, `contracts`, `api-client`, `client-core`) agreed in the plan.
- The list of targets each crate must build for (native host, iOS, Android ABIs, `wasm32-unknown-unknown`).

## Procedure

1. List candidate shared behavior and keep only what is truly common: DTOs, pure validation, request building and
   response mapping, error mapping, synchronization and local state machines.
2. Leave navigation, rendering, accessibility, lifecycle, permissions and OS integrations to SwiftUI, Compose and
   Leptos.
3. Place pure types and rules in `domain`/`contracts` with no I/O; put transport behind a trait in `api-client`
   with target-specific adapters (for example `reqwest` natively, the browser fetch API on WASM).
4. Abstract secure storage, offline persistence and clocks as traits implemented per platform.
5. Keep server-only dependencies (SQLx, server auth, secrets) out of these crates; enforce with feature flags and a
   `cargo tree` check per target.
6. Compile every crate for every required target early (`cargo check -p <crate> --target <triple>`), and run unit
   tests natively.
7. Document the public API, error model, threading and cancellation behavior for binding authors.

## Constraints

- No speculative abstraction: share only behavior that has at least two real consumers.
- Do not force browser code onto Tokio-only APIs or native TLS.
- Public types crossing UniFFI must be binding-friendly (see `uniffi-integration`).

## Completion

Each shared crate builds for all its required targets with receipts, its unit tests pass, and no server-only
dependency appears in its dependency tree for client targets (input to Gate E).

## Does not apply

- Server code: `express-to-axum`. Browser target checks in depth: `rust-wasm-compatibility`.
- Generating native bindings: `uniffi-integration`.
