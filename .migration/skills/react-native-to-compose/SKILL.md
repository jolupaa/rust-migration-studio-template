---
name: react-native-to-compose
description: Rebuild React Native or Expo user journeys as a native Jetpack Compose Android app on top of the shared Rust core, preserving behavior, identity and session continuity. Use for Android screens and platform integrations under an approved contract; not for iOS or shared Rust logic.
---

# React Native to Compose

## Required inputs

- The mobile inventory: screens, navigation, state and hooks, native modules, Expo config plugins and managed
  features, permissions, push, deep links, background tasks, biometrics, file pickers, PDF and offline behavior.
- Feature specifications, reference captures from the legacy app and the shared Rust API from `uniffi-integration`.
- Tools from `doctor --scope android`: Android SDK, NDK, `adb`, Gradle, `cargo-ndk`, an emulator or device.
- The existing `applicationId`, signing configuration and supported ABIs and API levels.

## Procedure

1. Map each React Native screen and navigator to Compose destinations with Navigation Compose, preserving deep
   links, intent filters and back-stack behavior.
2. Replace Expo-managed features with explicit native implementations; list every one and its replacement.
3. Put state in ViewModels that call the shared core through the generated Kotlin bindings; keep UI, lifecycle,
   permissions and accessibility in Kotlin.
4. Store credentials with Keystore-backed storage; migrate existing app data and sessions if the brief requires it.
5. Reproduce runtime permission flows (including "don't ask again"), notifications (FCM), background work
   (WorkManager), configuration changes and process death.
6. Support TalkBack, font scaling and dark theme.
7. Build per required ABI with Gradle and `cargo ndk`, run Compose UI tests and instrumented tests on an emulator
   or device, and Maestro flows where shared journeys exist. Record commands and exit codes.

## Constraints

- Never change the `applicationId` or signing keys, access signing secrets, or publish to Google Play without an
  owner decision.
- No server secrets in the app or bindings.
- A missing SDK, NDK, emulator or device leaves the pair `blocked`, never `verified`.

## Completion

The required Android build and native test evidence exist for each in-scope journey and ABI, and any unavoidable
platform difference has an owner decision (Gate G).

## Does not apply

- iOS: `react-native-to-swiftui`. Rust bindings: `uniffi-integration`. Shared logic: `shared-rust-core`.
