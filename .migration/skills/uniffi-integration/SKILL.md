---
name: uniffi-integration
description: Expose shared Rust crates to Swift and Kotlin through UniFFI with reproducible bindings, native libraries for every required target and smoke tests of real native calls. Use when iOS or Android code must call the shared core; not for web or server integration.
---

# UniFFI integration

## Required inputs

- The shared crate's public API and its documented threading, error and cancellation behavior.
- Required targets: iOS device and simulator triples (XCFramework) and Android ABIs (for example arm64-v8a,
  armeabi-v7a, x86_64).
- Tools reported by `doctor --scope ios` / `--scope android`: Xcode, `uniffi-bindgen`, `cargo-ndk`, SDK and NDK.

## Procedure

1. Define the boundary in a dedicated `mobile-bridge` crate: records, enums, objects and errors with UniFFI
   attributes; keep it thin and delegate to the shared core.
2. Decide ownership and threading: objects crossing the boundary are `Send + Sync` or wrapped; async functions have
   defined cancellation; errors map to Swift `throws` and Kotlin exceptions.
3. Generate Swift and Kotlin bindings from the same build with a pinned `uniffi-bindgen` version; check the
   generated files are reproducible (regenerate and diff).
4. Build native libraries: iOS static libraries combined into an XCFramework; Android `.so` files per ABI with
   `cargo ndk`.
5. Integrate into the Xcode and Gradle projects in the authorized paths only.
6. Write smoke tests that call the real binding from Swift (XCTest) and Kotlin (instrumented or JVM test), covering
   success, error mapping, async cancellation and callbacks.
7. Record binary sizes, tool versions, commands and exit codes as evidence.

## Constraints

- Rust unit tests alone never prove the binding works; native calls must run.
- No server secrets or privileged logic in the bridge or generated code.
- Generated bindings and lockfiles are a shared write scope; one writer at a time.
- A target that cannot be built here is recorded as `blocked`, not skipped silently.

## Completion

Bindings regenerate reproducibly, native libraries build for every required target, and Swift and Kotlin smoke
tests pass with receipts (Gate E), or each missing target is recorded as blocked with the reason.

## Does not apply

- Browser targets: `rust-wasm-compatibility`.
- Building screens: `react-native-to-swiftui`, `react-native-to-compose`.
