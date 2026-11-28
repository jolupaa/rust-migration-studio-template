# Discover the source application

## Roles

Director (owner conversation), analyst (inventory).

## Inputs

- The owner's migration objective; the repositories and platforms in scope; the target profile.
- Read-only access to the legacy repositories at an agreed commit.

## Steps

1. Director: confirm with the owner the repositories, supported platforms, target profile, allowed behavior changes,
   production constraints, budget and release scope. Record them in `migration-project/brief.md`.
2. Director: `python .migration/scripts/migration.py resume` (recover any earlier Run), then `python .migration/scripts/migration.py doctor --scope …` for the scopes in the brief.
   Missing tools block only their own platform.
3. Analyst (`legacy-repository-analysis`): pin the source SHA and run `python .migration/scripts/migration.py discover`. Trace the whole repository,
   not only the README or a few entry points: Express routes and middleware, Next.js routes and server actions,
   React Native screens and navigation, shared libraries, schema and migrations, jobs, integrations, realtime
   transports, build scripts and deployment topology.
4. Analyst: mark every unresolved component `unknown` or `blocked` with the reason; list unsupported technology and
   the specialist it needs.
5. Analyst (`feature-specification-extraction`): draft specifications for the features in the first slice.
6. Director: `python .migration/scripts/migration.py status`, then review the inventory and unknowns with the owner and agree scope and exclusions.

## Gate

**Gate A (part 1):** every in-scope component is inventoried or explicitly marked unknown/blocked, and the owner has agreed scope. The baseline workflow completes Gate A.
