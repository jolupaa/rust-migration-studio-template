# Migrate Next.js to Leptos

## Roles

Client engineer (Leptos specialty); QA (visual parity); security reviewer.

## Inputs

- A web contract, the route inventory, reference screenshots at fixed viewports with synthetic fixtures.

## Steps

1. Client engineer (`nextjs-to-leptos`): inventory routes, layouts, forms, caching, server actions, middleware, SSR,
   metadata and uploads/downloads for the scope.
2. Port to Leptos components, signals/resources and routing; CSR for authenticated areas, SSR where required;
   genuine server work moves to the server layer.
3. Build with Trunk or cargo-leptos; check `rust-wasm-compatibility` and the bundle size budget.
4. QA (`visual-parity-testing`): Playwright journeys and toleranced screenshots for loading, empty, error, disabled,
   permission, responsive and keyboard states; record with `python .migration/scripts/migration.py evidence …`.
5. Security reviewer: no client-side secret exposure; cookies, CSRF, XSS and CORS preserved.
6. Director: `python .migration/scripts/migration.py accept <task> <report.json>`.

## Gate

**Gate F:** browser builds, representative UI flows and approved parity tests pass; no unintended client-side secret exposure; public-page rendering and metadata requirements are met where applicable.
