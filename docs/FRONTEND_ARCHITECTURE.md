# Frontend architecture — Phase 1, Part 1

## Framework (verified by inspection)

- **TanStack Start v1** (React 19, TanStack Router file-based routing), built with **Vite 8** via `@lovable.dev/vite-tanstack-config`; SSR on Cloudflare Workers.
- TypeScript strict (`noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `noPropertyAccessFromIndexSignature`).
- Tailwind CSS v4 configured in `src/styles.css`; shadcn/ui primitives in `src/components/ui`.
- TanStack Query (provided in `__root.tsx`), react-hook-form + zod, recharts — all already installed.
- Package manager: bun. Tests: vitest + Testing Library (jsdom).

## Entry points

| File | Role |
|---|---|
| `src/router.tsx` | creates the router and QueryClient |
| `src/start.ts` | Start instance, request middleware (error page, CSRF) |
| `src/server.ts` | server entry |
| `src/routes/__root.tsx` | HTML shell, head, providers, `<Outlet />` — the only root layout |
| `src/routes/index.tsx` | `/` dashboard (Version 3): thin route composing `components/layout/app-shell.tsx` and feature sections fed by `lib/demo-fixtures.ts` |
| `src/routeTree.gen.ts` | generated, never edited |

## Structure

```text
src/
  routes/           file-based routes only (thin: compose feature components)
  components/
    ui/             shared primitives + field, typography, section
    layout/         app shell, navigation (Part 3)
  features/         portfolio/ analytics/ scenarios/ live/ — created per phase
  hooks/            generic reusable hooks
  lib/              generic utilities; lib/api/ = REST client (Phase 3)
  config/           static approved config: assets.ts, env.ts
  types/            shared domain types (domain.ts); API types mirror OpenAPI
  styles.css        design tokens and Tailwind setup
  test/             tests
```

Directories are created when they receive real code, not as empty placeholders.

## Module boundaries

See `src/features/README.md`. Features are independent; shared pieces go to `components/`, `hooks/`, `lib/`, `types/`, `config/`. Features never import each other.

## Types

- `src/types/domain.ts`: currencies, valuation series, date strings.
- `src/config/assets.ts`: approved 5-symbol catalog as a literal union; portfolio size 3–6.
- API request/response types (Phase 3) will mirror the backend OpenAPI schema in `src/lib/api/types.ts`.

## Styling and shared UI

- Design tokens (colors, type scale, radius, shadows, control heights) live only in `src/styles.css`; see [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md).
- Shared UI components are in `src/components/ui/` (shadcn primitives restyled in place, plus `field`, `typography`, `section`). Presentation-only helpers such as `src/lib/financial-tone.ts` sit in `lib/`.
- Components use semantic utilities and cva variants; no raw colors.
- Reuse: extend an existing primitive with a variant before creating a new component; never duplicate a shadcn primitive; feature-specific widgets stay in their feature folder until two features need them.

## State management

No new library. Server state: TanStack Query. Form state: react-hook-form + zod. Shareable view state (tabs, selected series): URL search params. Local UI state: React state.

## API boundary (Version 4)

- Backend: separate Python FastAPI service, versioned REST (`/api/v1`), base URL from `VITE_API_BASE_URL` (`src/config/env.ts`).
- One client module `src/lib/api/client.ts` performs all requests (timeout, error envelope parsing, response shape checks); `src/lib/api/types.ts` mirrors the backend schemas. Components consume it via Query hooks.
- `src/hooks/use-backend-status.ts` polls `/health` (60 s) and yields `not_configured | checking | connected | unavailable`; `src/components/backend-status-badge.tsx` renders it in the header. "connected" requires a valid health response.
- `getMarketHistory` / `getExchangeRateHistory` fetch real source data (30 s timeout); `src/lib/api/request-state.ts` maps results to `idle | loading | success | empty | error` with Ukrainian messages. No dashboard view uses them yet.
- The API layer never imports `demo-fixtures`; the dashboard keeps working with the backend down.
- The frontend performs no financial calculations, no provider calls, holds no secrets, and never shows fabricated results. No Supabase/server-function substitute for the backend.

## Adding a feature

1. Start only the phase/part requested (docs/IMPLEMENTATION_PLAN.md).
2. Create `src/features/<name>/` with components, hooks and feature types.
3. Add a thin route file under `src/routes/` if it is a page.
4. Reuse `components/ui`; promote to shared only when used by 2+ features.
5. UI text in Ukrainian, identifiers in English; label every amount with its currency.
6. Verify with build/tests before reporting.

## Version 3 homepage

- `src/components/layout/app-shell.tsx` — sidebar (anchor nav + 5 approved assets), header (live backend status badge, demo badge), mobile Sheet nav.
- `src/features/portfolio/portfolio-overview.tsx` — metric cards and allocation; `features/analytics/performance-chart.tsx` — normalized index chart; `features/scenarios/` — real Monte Carlo stress test from the backend (form, results, fan chart, histogram; see docs/STRESS_PHASE_2_FRONTEND.md); `features/methodology/methodology-section.tsx`.
- `src/lib/demo-fixtures.ts` — the only source of synthetic values; `src/components/demo-label.tsx` marks every view of them.

## Version 6

`features/backtest` is an independent module: configuration usability checks, mutation-driven submission and real-result display. It shares only primitives, catalog, formatters and the central API client. `lib/api/backtest-schema.ts` validates incoming financial DTOs at runtime. The existing DEMO dashboard is unchanged; no real result falls back to fixtures. See [Version 6 methodology/report](VERSION_6_PORTFOLIO_BACKTESTING.md).
