# Product definition and architecture — stage 0.1

## Product

**Investment Portfolio Modeling and Stress Testing Platform with Currency Risk and Taxation** is an educational analytics application primarily for Ukrainian investors holding international USD-denominated assets. It will compare USD and UAH outcomes, hypothetical tax exposure, and future risk. It is not a brokerage, trading terminal, or execution service.

## This stage

Delivered: the existing frontend scaffold, an empty workspace, a separate Python package with infrastructure health endpoint and modeling-policy tests, and this architecture specification.

Not implemented: portfolio configuration, backtesting, tax calculation, performance metrics, Monte Carlo, VaR/CVaR, financial charts, live valuation, provider downloads, data-quality processing, or methodology UI. No authentication, database, or microservices are introduced. The Python service is **not deployed or connected to the preview**. Policy tests check configured assumptions, not financial-engine correctness.

## Deployment boundaries

```text
Investor browser
    ├── Lovable: TanStack Start / React 19 / TypeScript / Tailwind
    └── HTTPS REST /api/v1 → external Python 3.11+ / FastAPI / Uvicorn
                              ├── Yahoo Finance through yfinance
                              └── official NBU exchange-rate API
```

Retain TanStack routing and the current project framework. Recharts is already available for future visualizations. Deploy `backend/` independently on a Python-capable host behind managed HTTPS. Lovable does not host Python. Do not invoke Python through frontend SSR or substitute a JavaScript financial engine or Edge Functions. No Lovable Cloud connection is needed for this source-only foundation.

When real financial contracts and a deployed origin exist, add a typed frontend transport and public `VITE_FINANCIAL_API_URL` setting. Never invent an API origin. Set `FRONTEND_ORIGINS` on the Python host to an exact comma-separated allowlist; its development default is `http://localhost:8080`. No secrets belong in browser configuration. CORS is not authorization. Future public calculations need bounded inputs, runtime limits, and host-level rate limiting. Authentication requires a documented future product need.

## Responsibility separation

| Layer | Owns | Must not do |
| --- | --- | --- |
| Frontend | Input/configuration UI, usability validation, REST communication, loading/errors, backend-result formatting, interactive charts | Financial formulas, portfolio accounting, tax, FX conversion, risk calculations, direct provider requests |
| Python API | Pydantic validation, versioned schemas, errors, limits, orchestration | UI logic, order execution |
| Python providers (future) | Yahoo/NBU downloads, normalization, provenance, timeouts/retries, missing/stale identification | Invent observations |
| Python engine (future) | Historical accounting, monthly rebalancing, USD/UAH reporting, separate tax, correlated Monte Carlo, VaR/CVaR, live valuation | Duplicate frontend logic or rerun simulations for quote refresh |

Use one modular Python service. Add `api/`, `schemas/`, `providers/`, `engine/`, and `services/` under `backend/app/` when each is implemented; do not create speculative empty microservices. Keep numerical routines independent of provider networking for deterministic tests. Required dependencies are declared: FastAPI, Uvicorn, Pydantic, pandas, NumPy, yfinance, httpx, PyArrow, pytest. PyArrow may support a future explicitly designed file cache; no database or storage is introduced now. Freeze exact dependency versions before production.

## Financial invariants

1. Python is the single authoritative financial implementation. The frontend displays its results.
2. Initial assets: SPY, QQQ, GLD, TLT, BTC-USD. All provider calls are backend-only.
3. Historical currency conversion uses official NBU rates from `https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange`.
4. Prevent look-ahead bias: only observations known on or before the modeled date; never backward-fill from future prices. Specify shared calendars, timezone, market close, FX publication availability, adjusted-price conventions, and past-only carry-forward policy before implementation. Crypto and ETF calendars differ.
5. Monthly rebalancing. Exact execution timing, dividends, fees, fractional units, and missing-price behavior need methodology decisions before engine implementation.
6. Default hypothetical tax: 23% of positive UAH portfolio appreciation, reported separately and never deducted from holdings during historical simulation. This is a modeling assumption, not a claim of actual legal tax liability.
7. Monte Carlo includes selected assets and USD/UAH as a distinct jointly correlated factor. Validate covariance, calibration period, sample sufficiency, and reproducible seeded simulations. Do not assume FX independence.
8. VaR and CVaR use 95% confidence. Define horizon, currencies, losses, quantile conventions, and tail inclusion before implementing formulas.
9. Live valuation uses an existing holdings snapshot and fresh quotes; it never triggers historical backtesting or Monte Carlo.
10. Identify missing observations, stale quotes, source errors, and carried values. Never fabricate market results or replace unavailable values with zero.

## REST contracts — planned, not shipped

> Update (Version 5): health, system status, assets, market-data history and exchange-rate history now exist; see VERSION_4_BACKEND_FOUNDATION.md and VERSION_5_MARKET_DATA.md. Yahoo data is fetched via the chart API with httpx, not yfinance.

Only `GET /api/v1/health` exists. It reports service liveness, `stage: foundation`, and `financial_engine: not_implemented`, not provider readiness.

| Future endpoint | Request | Backend result |
| --- | --- | --- |
| `GET /api/v1/assets` | None | Supported symbols and source metadata |
| `POST /api/v1/backtests` | Portfolio weights, initial USD capital, dates, tax assumption | Dated USD/UAH series, holdings snapshot, separate tax, metrics, provenance/warnings |
| `POST /api/v1/simulations` | Portfolio, calibration dates, horizon, scenario count, seed, tax assumption | Fan quantiles, capital histogram, VaR/CVaR, units/loss convention, model metadata/warnings |
| `POST /api/v1/valuations` | Backend-generated holdings snapshot and as-of date | Current USD/UAH value, quote timestamps, missing/stale flags; no simulation |

Future requests must reject unsupported/duplicate symbols, invalid dates or weights, nonpositive capital, and oversized simulations. Define and test exact bounds in the feature stage rather than inventing them now. Results should include `schema_version`, `request_id`, `generated_at`, input assumptions, provenance, currencies/units, and structured quality warnings. Unavailable metrics are explicit nullable values with reasons; serialize nonfinite values safely and define decimal precision before adopting schemas.

Planned errors: 422 validation, 502 upstream failure, 503 unavailable service/data, 504 timeout. Standard error fields: `code`, `message`, `request_id`, `details`. Partial results need a documented completeness policy and explicit warnings. The frontend must never silently substitute demo numbers. Generate TypeScript types from Python OpenAPI once financial schemas are approved.

## Testing and next-stage gates

Foundation tests check policy defaults, health, and absence of analytics endpoints. Future tests must prove conservation/accounting, past-only observations, monthly execution, positive-only UAH tax without holdings deduction, FX correlation, risk conventions, and valuation isolation using clearly labeled deterministic fixtures. Keep network integration tests separate and opt-in; independently verify numerical results before displaying them.

Next: specify methodology and schemas, then implement providers and the historical engine. External deployment, HTTPS origins, dependency locking, market-data usage rights, provider availability, and operational limits are future deployment tasks, not completed in this stage.