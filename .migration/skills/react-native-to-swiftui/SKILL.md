---
name: react-native-to-swiftui
description: Rebuild React Native or Expo user journeys as a native SwiftUI iOS app on top of the shared Rust core, preserving behavior, identity and session continuity. Use for iOS screens and platform integrations under an approved contract; not for Android or shared Rust logic.
---

# React Native to SwiftUI

## Required inputs

- The mobile inventory: screens, navigation, state and hooks, native modules, Expo config plugins and managed
  features, permissions, push, deep links, background tasks, biometrics, file pickers, PDF and offline behavior.
- Feature specifications, reference captures from the legacy app and the shared Rust API from `uniffi-integration`.
- Tools from `doctor --scope ios`: Xcode, `xcodebuild`, `xcrun`, simulators. Without them, iOS work is blocked.
- The existing bundle ID, entitlements, App Group and Keychain access groups.

## Procedure

1. Map each React Native screen and navigator to SwiftUI views with `NavigationStack`, sheets and tab views,
   preserving deep links and universal links.
2. Replace Expo-managed features with explicit native implementations; list every one and its replacement.
3. Move state to Swift observable models that call the shared core through the generated bindings; keep UI,
   accessibility, lifecycle and permissions in Swift.
4. Store credentials in the Keychain with the legacy access group when session continuity is required; migrate
   existing app data on first launch if the brief demands it.
5. Reproduce permissions prompts and their denial paths, notification registration, background tasks and
   biometric authentication with the same user-facing behavior.
6. Support Dynamic Type, VoiceOver labels, Reduce Motion and dark mode.
7. Build with `xcodebuild` for simulator (and device when signing is approved), run XCTest and XCUITest journeys,
   and Maestro flows where shared journeys exist. Record commands and exit codes.

## Constraints

- Never change the bundle ID, entitlements or signing setup, access signing secrets, or submit to the App Store
  without an owner decision.
- No server secrets in the app or bindings.
- A missing simulator, device or signing capability leaves the pair `blocked`, never `verified`.

## Completion

The required iOS build and native test evidence exist for each in-scope journey, and any unavoidable platform
difference has an owner decision (Gate G).

## Does not apply

- Android: `react-native-to-compose`. Rust bindings: `uniffi-integration`. Shared logic: `shared-rust-core`.
