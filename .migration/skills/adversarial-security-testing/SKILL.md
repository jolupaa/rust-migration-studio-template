---
name: adversarial-security-testing
description: Attack an isolated instance of the application like a real adversary to find exploitable vulnerabilities, then report each to the director. Use for red-team campaigns on the replacement, the legacy app or the studio; not for fixing code or for routine functional review.
---

# Adversarial security testing

## Required inputs

- A red-team contract: target commit, isolated instances (URLs, builds, simulators), scope and authorized test path.
- The inventory, contracts and specifications, which map the attack surface.
- `.migration/protocols/red-team.md` (rules of engagement).

## Procedure

1. Map the attack surface from the records: every route and method, auth mechanism, role, upload, deep link,
   exported component, realtime channel, background job, binding function and configuration input.
2. Threat-model each feature: who should be able to do what, and what an attacker gains by breaking it.
3. Attack authorization first: other users' and tenants' resources (IDOR), role escalation through parameters,
   unauthenticated access, admin routes, mass assignment, and differences between legacy and replacement checks.
4. Attack sessions and tokens: replay, refresh rotation, fixation, logout and revocation, expiry, cookie flags, CSRF.
5. Attack inputs: SQL and command injection, SSRF, XSS (stored, reflected, DOM), path traversal, oversized and
   malformed bodies, Unicode tricks, integer overflow, deserialization, and race conditions on state changes.
6. Attack clients: secrets in WASM bundles and generated bindings, insecure mobile storage, deep-link and intent
   hijacking, certificate validation, logging of tokens or PII. Use OWASP ASVS, Top 10 and MASVS as checklists.
7. Audit dependencies (`cargo audit`, `cargo deny check`, npm advisories) and fuzz parsers and the UniFFI boundary
   (`cargo fuzz`, property tests) when the contract includes them.
8. For each success, write the exploit test (`exploit-regression-tests`) and tell the director at once with
   severity, impact, reproduction and suggested fix. Record everything in the campaign report.

## Constraints

- Only the isolated instances named in the contract, with synthetic data; never production or third parties.
- No denial of service beyond the local instance, no data exfiltration, no copying of discovered secret values.
- Report; do not fix. The director has the owning role fix it and a different session review it.
- A suspicion without a working reproduction is reported as `unconfirmed`, never as a confirmed finding.

## Completion

Every in-scope attack class was tried or recorded as not covered with a reason, every confirmed finding has an
exploit test and has been reported to the director, and the campaign report exists for the target commit.

## Does not apply

- Fixing vulnerabilities: the owning role under a fix contract.
- Reviewing a diff for regressions: `security-regression-audit`.
- Anything outside the isolated scope named in the contract.
