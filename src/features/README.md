# Feature modules

Each future module gets its own folder here when its phase starts (no empty placeholders):

| Folder | Owns | Phase |
|---|---|---|
| `portfolio/` | UAH capital, date range, asset selection, weights, input usability validation | 2 |
| `analytics/` | historical valuation cards, USD/UAH charts, metrics table | 4 |
| `scenarios/` | Monte Carlo settings, fan chart, final distribution, VaR/CVaR | 5 |
| `live/` | current valuation, timestamps, freshness, manual/auto refresh | 6 |

Rules: a feature may import from `@/components`, `@/hooks`, `@/lib`, `@/types`, `@/config`, never from another feature. Financial values come only from the backend API. See `docs/FRONTEND_ARCHITECTURE.md`.
