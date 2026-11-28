---
name: security-regression-audit
description: Independently audit a migrated change for authentication, authorization, session, secret-handling and web security regressions. Use for any change touching auth, roles, tokens, cookies, secrets, file access or data exposure; not for functional parity testing, which it does not replace.
---

# Security regression audit

## Required inputs

- The actual diff at the implementation SHA, the specification and the legacy behavior it replaces.
- The contract's threat-relevant areas (auth, roles, sessions, uploads, admin paths).
- Evidence and receipts from the implementer. You must be a different session from the implementer.

## Procedure

1. Read the diff, not the summary. List every entry point, trust boundary and data flow it changes.
2. Verify negative authorization cases: wrong role, other tenant's or user's resource (IDOR), unauthenticated,
   expired and revoked sessions, privilege escalation through parameters.
3. Verify session and token lifecycle: login, refresh rotation, replay rejection, logout and revocation, session
   fixation, cookie attributes and CSRF protection for cookie-authenticated routes.
4. Check web exposure: XSS in rendered output, CORS policy, open redirects, path traversal in file access, upload
   type and size limits, and error messages that leak internals.
5. Check secrets: nothing server-only in WASM bundles, generated bindings or client crates; no long-lived secrets in
   `localStorage`; native credentials in Keychain or Keystore-backed storage; logs redact tokens and PII.
6. Run dependency checks where available (`cargo audit`, `cargo deny check`) and record versions.
7. Report findings with severity, reproduction and required fix. Do not repair the code yourself; re-review the
   updated SHA.

## Constraints

- An implementer's self-review is never this audit.
- Do not preserve a legacy vulnerability for compatibility; it needs a behavior-change decision.
- Test against isolated instances only; no attacks on shared or production systems.

## Completion

All findings are recorded with severity; no critical or high finding remains open unless an owner decision
explicitly accepts it; the verification report names you as security reviewer.

## Does not apply

- Behavioral equivalence: `functional-parity-testing` and `api-contract-preservation`.
- General code style review.
