# Compatibility boundaries

## Rules

List deployed clients, minimum versions, protocols, identifiers, schema and data representation. Compare routes, auth decisions, errors, pagination, event order, time zones, precision and storage effects.

Use additive contracts and test legacy clients against both backends during coexistence. Preserve existing infrastructure where it meets requirements. A protocol change, user-visible adaptation or known legacy bug fix needs an explicit decision.

Record per-platform applicability and fallback behavior. A missing simulator or service stays blocked. Test restored data and routing before traffic shifts.

## Enforced by

- Legacy-versus-replacement comparisons are recorded as receipts with `migration.py evidence` and checked by `migration.py status` / `release-gate` (`record_gate.py`).
- Approved deviations live in parity-matrix entries (`schemas/parity-matrix.schema.json`); an unapproved exclusion or removed pair is rejected (`test_records.py`).
