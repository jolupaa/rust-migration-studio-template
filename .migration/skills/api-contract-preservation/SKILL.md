---
name: api-contract-preservation
description: Preserve observable HTTP, authentication, error and event contracts when a service is replaced, by replaying one corpus against legacy and replacement. Use when a migrated endpoint, middleware or event must stay compatible with deployed clients; not for database transaction semantics or UI comparison.
---

# API contract preservation

## Required inputs

- The feature specification and its passing characterization suite at the pinned legacy SHA.
- `migration-project/contracts/openapi.yaml` and `events.md`, and the list of client versions still deployed.
- Isolated legacy and replacement instances seeded from the same synthetic fixtures.

## Procedure

1. Build a contract table per endpoint or event: method and path, inputs, headers, auth context, status, body
   schema, emitted events, side effects and error bodies. Add it to `contracts/openapi.yaml` or `events.md`.
2. Note the details clients actually depend on: null versus omitted fields, field order where parsed positionally,
   date and time-zone formats, integer precision beyond 2^53, decimal rounding, Unicode normalization, pagination
   tokens, sort stability, multipart limits, idempotency keys, retry and cache headers.
3. Record cookie and session attributes (`Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, `Max-Age`) and CORS
   responses, including preflight.
4. Replay the same request corpus, including every negative and permission case, against both instances with
   equivalent state. Normalize only fields with written rules (generated IDs, timestamps).
5. Compare status, headers, body and side effects. Any difference is a regression unless an owner decision
   record approves it.
6. Store the normalized comparison with `migration.py evidence <feature> <platform> --kind target …`.
7. Return the comparison, approved deviations and remaining risks for independent review.

## Constraints

- Never change a public contract silently; versioned changes need a decision record and a compatibility window for
  installed mobile clients.
- Use isolated state; never replay against production.
- Do not loosen normalization rules to make a diff disappear.

## Completion

Every contract row has a passing legacy-versus-replacement comparison with a receipt, or an approved deviation, and
an independent reviewer has checked the corpus covers the specification.

## Does not apply

- Transaction, constraint and data-migration semantics: use `database-compatibility`.
- Socket.IO and event-stream behavior: use `realtime-compatibility`.
- Screens and interaction states: use `visual-parity-testing`.
