---
name: visual-parity-testing
description: Compare legacy and replacement interfaces across interaction states, viewports and accessibility with toleranced screenshots and scripted journeys. Use when a migrated web or mobile screen needs visual and interaction evidence; not for API or data comparison.
---

# Visual parity testing

## Required inputs

- Reference captures of the legacy UI at fixed viewports or devices, with synthetic fixtures and a frozen clock.
- The list of states per screen: default, loading, empty, error, disabled, permission-denied, responsive breakpoints,
  focus and keyboard states.
- Approved design adaptations (decision records), if any.

## Procedure

1. Script each journey once and run it against both builds: Playwright for web (fixed viewport, locale, time zone,
   fonts), XCUITest or Maestro for iOS, Compose UI tests or Maestro for Android.
2. Drive every listed state deterministically; stub only external third parties, never the system under test.
3. Capture screenshots per state and compare with a stated tolerance; mask only regions with written rules
   (timestamps, generated avatars).
4. Assert accessibility: roles and labels, focus order, keyboard operation, contrast, and screen-reader names.
5. Classify differences as regression or approved adaptation; native platforms are expected to differ from the web
   in idiomatic ways — review those rather than demanding pixel identity.
6. Store captures as sanitized evidence with checksums; never commit screenshots containing real data.
7. Hand results to the independent reviewer with the diff images.

## Constraints

- Do not raise tolerances or add masks to hide a regression.
- A screenshot without the scripted interaction that produced it is not evidence.

## Completion

Each in-scope screen and state has a passing comparison or an approved adaptation, with receipts, on each required
platform (inputs to Gates F and G).

## Does not apply

- API and data equivalence: `functional-parity-testing`, `api-contract-preservation`.
