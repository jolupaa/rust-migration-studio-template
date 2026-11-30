# Migration guide

The director follows the workflows in `.migration/workflows/`, each ending at a gate:

| Workflow | Gate |
| --- | --- |
| `discover`, `baseline` | A: every in-scope component inventoried or marked unknown/blocked; reproducible baseline |
| characterization (QA) | B: agreed specification and legacy evidence, or an owner-accepted limitation |
| `plan`, `foundation` | C: destination compiles on available targets; first vertical slice has a real verification path |
| `migrate-backend` | D: scoped tests, contract and database parity, security review, rollback feasible |
| shared core / bindings | E: required target builds and binding smoke tests pass, or targets marked blocked |
| `migrate-web` | F: browser builds, UI flows and parity tests pass; no client-side secret exposure |
| `migrate-mobile` | G: real native build and test evidence; missing simulators/devices stay unverified |
| `review`, `integrate` | H: independent review; integrated commit revalidated; parity matrix updated |
| `red-team` | R: integrated commit attacked; every exploit test fails to break it; no open critical/high finding |
| `release` | I: staged rollout and rehearsed rollback; deployment needs separate owner approval |

Start with one thin vertical slice (for example, login plus one protected screen) across every required platform
before widening scope. Migrate observable behavior, not syntax. Each skill in `.migration/skills/` states its inputs,
procedure, constraints and when it does not apply.
