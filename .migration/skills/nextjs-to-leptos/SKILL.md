---
name: nextjs-to-leptos
description: Port Next.js routes, layouts, forms, data loading, middleware and SSR/CSR behavior to idiomatic Leptos without moving server-only work into the browser. Use for Next.js pages, app routes and admin panels under an approved contract; not for API-only routes or mobile screens.
---

# Next.js to Leptos

## Required inputs

- The web inventory: public and private routes, layouts, components, forms, server actions, middleware, caching,
  metadata/SEO needs, uploads and downloads.
- Feature specifications and reference screenshots captured at fixed viewports with synthetic fixtures.
- The approved rendering mode per route group (CSR by default for authenticated areas; SSR where SEO, first paint
  or server behavior requires it).

## Procedure

1. Map each route to a Leptos route, preserving URL semantics: dynamic segments, query parameters, redirects,
   rewrites, trailing slashes, deep links and 404/error pages.
2. Move server actions, route handlers and middleware logic to the server layer (Axum handlers or Leptos server
   functions); browser code calls them, never reimplements privileged checks.
3. Port components to Leptos components with signals and resources; port forms with the same validation messages,
   disabled and pending states, and progressive enhancement where the legacy page worked without JavaScript.
4. Recreate data loading and caching semantics explicitly (stale data, revalidation, loading and error boundaries).
5. Preserve session behavior: cookies, auth redirects, CSRF protection and logout.
6. Port metadata (title, description, canonical, Open Graph) for public routes rendered with SSR.
7. Run Playwright journeys and toleranced screenshots through `visual-parity-testing`; check keyboard and screen
   reader behavior.
8. Record the build (Trunk or cargo-leptos), bundle size and journey results as evidence.

## Constraints

- No secrets, privileged authorization or database access in browser bundles.
- Do not silently change URLs, form behavior or cookie attributes.
- Intentional design adaptations need review, not pixel identity across platforms.

## Completion

Browser builds pass, representative flows and approved parity tests pass with receipts, public pages render their
required metadata, and no client-side secret exposure exists (Gate F).

## Does not apply

- Pure API routes: `express-to-axum`. Browser target problems: `rust-wasm-compatibility`.
