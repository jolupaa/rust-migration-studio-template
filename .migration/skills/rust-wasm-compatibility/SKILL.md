---
name: rust-wasm-compatibility
description: Make shared Rust code and its dependencies compile and behave correctly for wasm32 browser targets without leaking server-only code or secrets. Use when a crate is consumed by Leptos or other browser code; not for native-only or server-only crates.
---

# Rust WASM compatibility

## Required inputs

- The crates consumed by the browser and their feature flags.
- The installed target (`rustup target list --installed` must include `wasm32-unknown-unknown`); `doctor` reports it.
- The browser bundle size budget from the plan, if any.

## Procedure

1. Run `cargo check -p <crate> --target wasm32-unknown-unknown` for every browser-facing crate, with the exact
   feature set the web build uses (CSR and SSR builds separately).
2. For each failure, find the dependency path with `cargo tree -p <crate> --target wasm32-unknown-unknown -i <dep>`.
   Typical causes: Tokio runtime features, native TLS, `std::fs`/`std::net`, threads, `getrandom` without its WASM
   backend, and C dependencies.
3. Fix by feature-gating server or native code, moving it to a server crate, or using browser-compatible
   alternatives (fetch-based HTTP, `wasm-bindgen-futures`, browser time and randomness).
4. Confirm no server-only crate (SQLx, server auth, secret loaders) appears in the WASM dependency tree.
5. Build the actual web app (Trunk for CSR, cargo-leptos for SSR) and record the output bundle size against the
   budget.
6. Run browser-level tests for the affected flows (see `visual-parity-testing` or Playwright journeys).
7. Store commands, exit codes and sizes as evidence.

## Constraints

- Never mark a WASM target as passing from a native build or from `cargo check` of a different feature set.
- Never embed API keys or server secrets in browser code; the bundle is public.
- Avoid adding `unsafe` or JS shims without review.

## Completion

The browser build compiles and runs its flows on the required configuration with receipts, and no server-only
dependency remains in the WASM tree (input to Gates E and F).

## Does not apply

- Native-only crates and mobile bindings: `uniffi-integration`.
- Porting Next.js pages: `nextjs-to-leptos`.
