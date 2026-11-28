---
name: feature-specification-extraction
description: Turn inventoried legacy behavior into reviewable feature specifications with rules, states, permissions and edge cases tied to evidence. Use when a feature must be specified before characterization or migration; not for inventory sweeps or implementation.
---

# Feature specification extraction

## Required inputs

- Inventory rows for the feature (`migration-project/inventory/features.json`) and the pinned source SHA.
- The template `.migration/templates/feature-spec.md`.
- Read-only legacy source; runtime observations from an isolated baseline environment when available.

## Procedure

1. Copy the template to `migration-project/specifications/<FEATURE-ID>.md` and fill in the source SHA and the
   platforms in scope. Justify every platform you remove.
2. Describe observable behavior from the user's or client's point of view. Cite `path:line` or a runtime
   observation for every statement; mark the rest **unknown**.
3. Record contracts: requests, responses, events, error codes, headers and cookies, null versus omitted fields,
   ordering, pagination, limits, idempotency and time zones.
4. Record rules and permissions, including negative cases: which roles must be refused, with which status and body.
5. Record states and edge cases: loading, empty, error, disabled, offline, reconnect, concurrency, Unicode and
   boundary values. Note platform-specific differences (web vs iOS vs Android).
6. List known legacy defects separately. A defect the migration will fix needs a behavior-change decision record
   (`.migration/templates/decision-record.md`); never preserve a vulnerability only for compatibility.
7. Name the characterization tests that will prove each statement, with synthetic fixtures only.
8. Submit the specification for review by a session other than its author.

## Constraints

- Specify behavior, not implementation; do not prescribe Rust structure here.
- No guesses presented as facts; uncertainty is written down.
- Synthetic examples only — never production records, tokens or screenshots with real data.

## Completion

The specification covers every inventoried behavior of the feature, each statement has evidence or is marked
unknown, and an independent reviewer has accepted it or listed the gaps (input to Gate B).

## Does not apply

- Repository-wide inventory: use `legacy-repository-analysis`.
- Writing the tests themselves: use `characterization-testing`.
- HTTP/event contract comparison mechanics: use `api-contract-preservation`.
