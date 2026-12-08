# Version 3 merge notes

Sources: `pixel-perfect-replica-main` (Version 1) and `pixel-perfect-screenshot-main` (Version 2). Both archives were extracted and inspected file by file. `package.json`, `bun.lock`, Vite/TS/Start config, `router.tsx`, `start.ts`, `server.ts` and `routeTree.gen.ts` were identical between V2 and the target project and were not modified. No dependencies were added.

## From Version 2 (baseline)
- `src/styles.css` (dark-first terminal tokens), restyled shadcn primitives (badge, button, card, dialog, drawer, input, select, sheet, table, alert-dialog), `field.tsx`, `section.tsx`, `typography.tsx`.
- `src/types/domain.ts`, `src/config/assets.ts`, `src/config/env.ts`, `src/lib/financial-tone.ts`, `src/features/README.md`.
- Tests (`src/test/*`), `AGENTS.md`, all of `docs/`.

## From Version 1
- `backend/` in full: `app/__init__.py`, `app/main.py` (FastAPI, `/api/v1/health`), `app/policy.py` (modeling policy, NBU URL constant), `pyproject.toml`, `tests/test_foundation.py`. Unchanged.
- README application instructions (generic template text from V2 removed).
- `docs/architecture.md` kept as `docs/STAGE_0_1_ARCHITECTURE.md` (planned REST contracts); V2's `docs/ARCHITECTURE.md` remains authoritative.
- App title/metadata in `__root.tsx`.

## Reconciled
- `src/routes/__root.tsx`: V2 shell (QueryClientProvider, Outlet, HeadContent, Scripts, error handling, stylesheet) + V1 title/description; `lang="uk"`. V1's Google Fonts link was not restored (V2 design system defines its own font stack).
- `src/routes/index.tsx`: V2's blank placeholder removed. V1's light-theme workspace was used only as a structural reference (sidebar, branding, nav, asset universe, topbar, summary, footer) and rebuilt with V2 tokens and primitives.

## Demo fixture isolation
- All synthetic values live in `src/lib/demo-fixtures.ts`; static and deterministic. `DEMO_MODE_ENABLED` toggles the disclosure banner; every metric and chart shows a DEMO badge.
- No API client exists; nothing falls back from API to fixtures. The stress-test button only validates input ranges and stores settings in component state.

## Known limitations
- No backend connection, real data, backtesting, tax, Monte Carlo, VaR/CVaR calculations (by scope).
- The Python backend tests were not executed in this environment as part of the frontend build.
- Header status is static ("не підключено") because no health check is wired yet.
