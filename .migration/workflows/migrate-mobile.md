# Migrate React Native to SwiftUI and Compose

## Roles

Client engineers (iOS and Android specialties, dispatched separately); QA.

## Inputs

- Mobile contracts per platform, the shared Rust API and bindings, the mobile inventory, existing app identifiers.

## Steps

1. Director: confirm `python .migration/scripts/migration.py doctor --scope ios` / `--scope android`; a missing platform is recorded blocked, not
   skipped. Dispatch iOS and Android contracts separately with `python .migration/scripts/migration.py dispatch <task>`.
2. iOS (`react-native-to-swiftui`) and Android (`react-native-to-compose`): rebuild screens, navigation, state,
   permissions, push, deep links, background tasks and secure storage natively on the shared core.
3. Inventory every Expo-managed feature and its native replacement.
4. Run real builds and native tests (XCTest/XCUITest, Compose UI/instrumented, Maestro for shared journeys); record
   with `python .migration/scripts/migration.py evidence …`.
5. Preserve bundle/application IDs, entitlements, signing and session continuity; no store submission or signing
   secret access without an owner decision.
6. Director: `python .migration/scripts/migration.py accept <task> <report.json>` after review.

## Gate

**Gate G:** required platform builds and actual native test evidence exist; missing simulator, device or signing capabilities stay explicitly unverified; the owner approved any unavoidable platform difference.
