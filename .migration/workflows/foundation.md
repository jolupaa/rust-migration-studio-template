# Bootstrap the Rust destination

## Roles

Rust engineer, client engineer, release engineer; director integrates.

## Inputs

- The accepted plan and the target profile; the agreed location for the replacement.

## Steps

1. Director: `python .migration/scripts/migration.py dispatch <FOUNDATION-task>` for the workspace contract (one writer for `Cargo.toml`/`Cargo.lock`).
2. Rust engineer: create the Cargo workspace (`crates/domain`, `contracts`, `api-client`, `client-core`,
   `backend/`), `rust-toolchain.toml`, versioned API boundary, environment configuration and minimal integration
   tests. Keep the legacy sources and history untouched.
3. Client engineer (`shared-rust-core`, `rust-wasm-compatibility`): compile shared crates for native and
   `wasm32-unknown-unknown` early; scaffold Leptos, Xcode and Gradle projects only for required platforms.
4. Release engineer: add CI jobs per platform with actual paths; define fallback and rollback before any traffic.
5. Each engineer records checks with `python .migration/scripts/migration.py evidence …`; a different session reviews; the director records
   `python .migration/scripts/migration.py accept <task> <report.json>`.

## Gate

**Gate C (complete):** the foundation compiles on the available required targets, contracts are reviewed, and the first slice has a realistic verification path. Unavailable platforms are recorded as blocked.
