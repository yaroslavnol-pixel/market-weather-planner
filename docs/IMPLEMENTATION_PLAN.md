# Implementation plan — stage 0.3

Documentation only. No application functionality is implemented by this document.

Related: [FINANCIAL_MODEL.md](FINANCIAL_MODEL.md), [DATA_POLICY.md](DATA_POLICY.md), [ACCEPTANCE_CRITERIA.md](ACCEPTANCE_CRITERIA.md), [LOVABLE_PROJECT_INSTRUCTIONS.md](LOVABLE_PROJECT_INSTRUCTIONS.md).

## 1. Source review and consistency notes

- `docs/PROJECT_SPEC.md` and `docs/ARCHITECTURE.md` were missing at stage 0.3 and were restored in Phase 1 Part 1 from approved decisions only.
- The current Lovable checkout is the template scaffold (placeholder home page). Phase 1 starts from it.
- Portfolio size 3–6 with only 5 supported symbols: 6 assets become possible only after a new approved asset (FINANCIAL_MODEL §1). **Impact:** the UI must cap selection at the catalog size.
- Live mode (60 s polling, lightweight endpoint) is defined here and in the brief but has no detailed data rules in DATA_POLICY.md. **Impact:** stale-quote thresholds and the live-endpoint schema must be decided before Backend Phase 6 / Frontend Phase 6.
- Open decisions listed in FINANCIAL_MODEL §8 (tolerances, quantile method, RNG, covariance repair, calibration window, serialization precision) block the corresponding backend phases, not the frontend shell.

## 2. Workstreams

| | Workstream A — Lovable frontend | Workstream B — Python backend |
|---|---|---|
| Stack | React, TypeScript, TanStack Start | Python 3.11+, FastAPI, Uvicorn, Pydantic, pandas, NumPy, yfinance, httpx/requests, PyArrow, pytest |
| Owns | UI, design system, input usability validation, configuration, charts, API client, live UI, responsive behavior, frontend tests | config, Yahoo/NBU providers, calendar sync, Parquet cache, accounting, rebalancing, tax, metrics, Monte Carlo, VaR/CVaR, REST API, live valuation |
| Never | financial calculations, provider calls, secrets | presentation details |
| Hosted | Lovable | separately (not on Lovable hosting) |

Contract: a versioned REST API (`/api/v1/...`) documented as an OpenAPI schema produced by the backend; the frontend types mirror it. The contract is the only coupling.

## 3. Sequence

```mermaid
flowchart LR
  F1[F1 Shell] --> F2[F2 Configuration] --> F3[F3 API integration] --> F4[F4 Historical dashboard] --> F5[F5 Monte Carlo UI] --> F6[F6 Live mode] --> F7[F7 Final QA]
  B1[B1 Foundation + health] --> B2[B2 Data providers + cache] --> B3[B3 Accounting + tax] --> B4[B4 Metrics] --> B5[B5 Monte Carlo + VaR] --> B6[B6 REST + live] --> B7[B7 Audit + deploy]
  B1 --> F3
  B4 --> F4
  B5 --> F5
  B6 --> F6
  B7 --> F7
```

Frontend phases 1–2 can proceed before the backend exists. From Phase 3 onward, each frontend phase depends on the matching backend contract being available (a deployed endpoint, or at minimum an agreed schema; mock responses are allowed only in tests and must never be shown as real results).

## 4. Frontend phases

Each phase has exactly three parts: 1 Foundation, 2 Functional development, 3 Validation and completion.

### Phase 1 — Project and frontend foundation
1. Inspect the project; define folder structure (routes, components, API layer, types); replace the placeholder.
2. Design tokens (colors, typography, spacing), reusable UI primitives, navigation.
3. Application shell; verify layout at desktop and small widths.
- Deliverables: shell, tokens, navigation. Depends on: nothing.
- Verify: build passes; shell renders at 1280 px and 375 px.
- Exit: shell approved; no financial values shown.

### Phase 2 — Portfolio configuration
1. Controls: initial capital (UAH), date range, asset selection, allocation inputs.
2. Input validation, weight normalization preview (labeled preview), tax rate (default 23%), RF rates (USD, UAH; default 0%).
3. Monte Carlo settings (scenarios 1,000, horizon 252, confidence 95%, seed 42); complete workflow; test all inputs.
- Deliverables: configuration form producing a typed request object. Depends on: F1.
- Verify: unit tests for usability validation (3–6 assets, no duplicates, nonnegative weights, nonzero total, positive capital, ordered dates).
- Exit: invalid inputs blocked with Ukrainian messages; request object matches the agreed schema.

### Phase 3 — Backend API integration
1. Central API client, environment-based base URL, typed interfaces.
2. Health check, asset catalog, historical analysis request.
3. Loading states, error handling, retry, connection status indicator.
- Depends on: F2, B1 (health), agreed schema for catalog/backtest.
- Verify: tests of the client against recorded/mock responses; manual check against a running backend.
- Exit: unreachable backend shows a clear status; no hard-coded URLs or secrets.

### Phase 4 — Historical analytics dashboard
1. Valuation cards: UAH net, UAH gross, USD, hypothetical tax.
2. Historical chart: normalized USD, gross UAH, net UAH indices (backend series).
3. CAGR, volatility, Sharpe, MDD and comparison table across the three series.
- Depends on: F3, B3, B4.
- Verify: displayed values equal API values (format-only transforms); null metrics show reason.
- Exit: every figure traceable to a response field.

### Phase 5 — Monte Carlo visualization
1. Simulation settings wired to the Monte Carlo request.
2. Fan chart from backend 5/25/50/75/95 percentiles, historical start point labeled.
3. Final-value histogram, VaR/CVaR 95% indicators (UAH and %), methodology notes.
- Depends on: F4, B5.
- Verify: chart data equals response; negative VaR shown as gain, not clamped.
- Exit: methodology text matches FINANCIAL_MODEL §6–7.

### Phase 6 — Live mode
1. Integrate the lightweight live valuation endpoint.
2. 60 s polling, manual refresh, timestamps, stale-data indicators.
3. Verify live refresh updates only current valuation.
- Depends on: F5, B6.
- Verify: network inspection shows only live-endpoint calls during polling.
- Exit: no backtest or Monte Carlo requests triggered by live refresh.

### Phase 7 — Final integration and QA
1. Audit all contracts and data flows against the OpenAPI schema.
2. Test workflows, errors, screen sizes, visualization accuracy.
3. Final review, defect fixes, demo preparation.
- Depends on: F6, B7.
- Exit: all [acceptance criteria](ACCEPTANCE_CRITERIA.md) pass or are listed as known limitations.

## 5. Backend phases (separate repository/service)

Each phase also has parts 1 Foundation / 2 Functional / 3 Validation.

| Phase | Scope | Part 3 verification | Unblocks |
|---|---|---|---|
| B1 | Project, dependencies, config, FastAPI structure, `/health` | pytest smoke, health returns 200 | F3 |
| B2 | Yahoo + NBU providers, XNYS calendar sync, BTC UTC candles, Parquet cache | fixture tests: no backfill, no lookahead, gaps diagnosed | B3 |
| B3 | Initialization (UAH→USD), monthly rebalancing, accounting, hypothetical tax | hand-computed fixtures; value preserved at rebalance | B4, F4 |
| B4 | CAGR, volatility, Sharpe, MDD on 3 series | reference-value tests; null + reason for undefined | F4 |
| B5 | Mean/covariance, Cholesky, correlated simulation incl. FX, VaR/CVaR | seed reproducibility, empirical correlation check, VaR/CVaR formula tests | F5 |
| B6 | REST endpoints, analysis management, live valuation | OpenAPI schema published; contract tests | F6 |
| B7 | Mathematical audit, data integrity, performance, deployment | full test suite, documented deployment URL | F7 |

Backend phase N must deliver its contract before frontend phase N that consumes it is completed.

## 6. Conditions for moving to the next phase

1. All three parts of the phase are done and reported with changed files.
2. Verification for the phase was executed (not assumed) and results reported.
3. No fabricated data introduced; incomplete items explicitly listed.
4. Dependencies for the next phase are available or explicitly mocked in tests only.
5. Owner approves continuing; the next stage is never started automatically.
