# Version 6 — historical portfolio backtesting

## Scope and architecture

Versions 1–5 remain intact. The independent Python FastAPI service now supplies historical backtesting; no Python runs on Lovable hosting. No database, Redis, workers, trading, tax, Monte Carlo, VaR/CVaR, optimization or stress calculations were added. Version 7 was not started.

```text
POST api/v1/routes.py -> services/backtest.py
                        -> Version 5 MarketDataService -> providers + atomic JSON cache
                        -> services/alignment.py -> domain/calendar.py (exchange_calendars XNYS)
                        -> domain/portfolio_engine.py (pure deterministic NumPy)
                        -> schemas/portfolio.py (Pydantic response)
Browser -> src/lib/api/client.ts -> Python API
        -> features/backtest (input validation and display only)
```

## Input schema

`POST /api/v1/portfolio/backtest` accepts positive finite `initial_capital_uah`, ISO `start_date` and `end_date`, `base_currency: UAH`, `rebalancing_frequency: monthly`, and at least one distinct supported asset with a finite non-negative fractional `weight`. Allocations must total 1 within absolute tolerance 1e-6. Invalid totals are rejected; only a residual within tolerance is removed by dividing by the total, so invested capital is conserved. No leverage or shorting. Unknown fields are rejected.

This Version 6 brief supersedes the older 3–6-asset minimum and raw-weight normalization preview for this endpoint only: one asset is valid and invalid weights are not silently normalized. Existing demo configurations are unchanged.

Future dates, reversed ranges, fewer than two completed NYSE sessions, missing required observations and ranges exceeding the Version 5 limit are rejected. The range check reserves 10 days for initial FX prehistory. Existing `MAX_HISTORY_DAYS` defaults to 7,320. Unsupported or pre-inception coverage is not shortened into a successful backtest.

## Initial conversion and alignment

Investment occurs at the first completed XNYS session on or after the requested start, within the range. The last completed session on or before the requested end is used. Weekend/holiday boundaries produce explicit warnings; missing prices on a scheduled session do not move the start or skip sessions.

Initial USD capital = original UAH capital / eligible historical UAH-per-USD NBU rate. Metadata retains the original capital, rate, rate date and effective investment date. Fractional holdings are permitted.

- **Calendar:** `exchange_calendars==4.13.4`, maintained Python-compatible package, added to pyproject and exact lock. XNYS sessions cover holidays, exceptional closures, DST and early closes. Calendar starts in 1993 (SPY inception year); unsupported earlier historical requests fail on unavailable source data rather than manufacturing rows. No manual weekday calendar. Current unclosed sessions are excluded using actual UTC session closes.
- **US ETFs:** corresponding session observation. Adjusted close is a total-return proxy, not an executable price. If any required adjusted close is absent, the whole asset series uses raw close with a warning; never splice adjusted and raw levels. Raw observations remain untouched. In that fallback dividends and split adjustments are not captured.
- **Bitcoin:** daily UTC candle labelled D completes at D+1 midnight. At the NYSE close of D, use D−1, the latest fully completed daily candle. This consistent lag applies on ordinary and early-close sessions. Monday uses Sunday; no future close, no filling a missing required candle.
- **NBU:** latest supplied official rate with date ≤ valuation date. Preserve `exchangedate`, not retrieval date. Fetch 10 days prehistory initially; if no eligible initial rate exists, search one older, non-overlapping window bounded by existing max-history capacity. No arbitrary maximum carry age. Rates older than four days are disclosed as stale, not replaced or expired.
- **Publication limitation:** NBU's endpoint supplies an effective rate date, not an independently verified historic publication timestamp. Every backtest discloses `publication_time_unknown`. Date-based selection does not prove an intraday point-in-time publication archive. This phase explicitly supersedes the older end-of-UTC-day BTC convention in DATA_POLICY with the Version 6 NYSE-close/previous-candle policy.

All selected assets, including zero-weight ones, require complete source coverage. Missing required prices or initial eligible FX fail the whole calculation with structured diagnostics. No missing price is a zero return.

## Calculation order and returns

At initial close: holdings_i = initial_USD × target_weight_i / aligned_price_i.

For each subsequent session:
1. Carry holdings from the previous close.
2. Value them using aligned closing prices: V_USD = sum(holdings_i × price_i).
3. Attribute asset P&L as holdings_i × (price_i − previous_price_i).
4. Calculate USD and UAH values/returns for that session from these pre-rebalance holdings.
5. If this is the first **actual XNYS session** of the month, replace holdings at its close: new_holdings_i = target_weight_i × V_USD / price_i.
6. New holdings affect only the following interval. Initial allocation is not a rebalance event. Record date, before/after value, previous and target weights. No commissions or tax withdrawals.

V_UAH = V_USD × historical_FX. Daily return = V_t / V_previous − 1; initial daily return is null, initial cumulative return is zero. Cumulative = V_t / V_initial − 1. No fixed-weight averaging between rebalances: weights drift with prices. Full float64 precision internally and JSON numeric results; round only display values.

Contributions are each asset's accumulated holdings-weighted USD profit / initial USD capital; they sum to total USD return. Asset price return is separately reported. `ending_weight` is pre-rebalance on the last session; `ending_value_usd` uses holdings after the last close.

Currency effect remains separate: (1 + UAH return) = (1 + USD return) × (1 + FX change). No advanced currency attribution. Annualization is reported only for ≥365 elapsed calendar days, using (final/initial)^(365.25/elapsed_days)−1; otherwise null plus a reason.

## API example — actual live verification

Illustrative allocation only, never a default recommendation:

```json
{"initial_capital_uah":100000,"start_date":"2024-01-02","end_date":"2024-12-31","base_currency":"UAH","rebalancing_frequency":"monthly","allocations":[{"symbol":"SPY","weight":0.4},{"symbol":"QQQ","weight":0.2},{"symbol":"GLD","weight":0.2},{"symbol":"TLT","weight":0.1},{"symbol":"BTC-USD","weight":0.1}]}
```

Actual live browser response excerpt (fields omitted for brevity):

```json
{
  "schema_version":"1",
  "metadata":{
    "initial_capital_uah":100000,
    "initial_capital_usd":2630.582095206027,
    "initial_exchange_rate":{"rate":38.0144,"rate_date":"2024-01-02","valuation_date":"2024-01-02","source":"nbu"},
    "methodology_version":"backtest-1.0"
  },
  "summary":{
    "final_value_usd":3448.996655197618,
    "final_value_uah":144992.3703878527,
    "total_return_usd":0.31111538449344334,
    "total_return_uah":0.44992370387852687,
    "exchange_rate_change":0.10587040700366179,
    "annualized_return_usd":null,
    "annualized_return_uah":null,
    "valuation_count":252,
    "rebalancing_count":11
  }
}
```

This 364-day interval intentionally has no annualized return. Provider adjusted prices may be revised after retrieval; live examples are observations, not immutable test expectations. Rebalance dates were Feb 1, Mar 1, Apr 1, May 1, Jun 3, Jul 1, Aug 1, Sep 3, Oct 1, Nov 1, Dec 2. Bitcoin's excess Dec 31 row was excluded by the existing provider and reported as a source warning. Initial NBU rate and all five assets were requested live; the repeated mobile run used the cache.

Full response also includes unique ID, calculation time, requested/effective ranges, allocations, providers, policy, time series with daily/cumulative USD/UAH returns and rate dates, contributions, rebalance history, warnings and source/cache metadata. OpenAPI `/docs` documents all Pydantic models.

Errors use the existing `{error:{code,message,request_id,details}}` envelope. 422 includes `invalid_allocation`, `missing_market_data`, `missing_exchange_rate`, `insufficient_trading_sessions`, range and schema errors; upstream failures retain 502/503/504. No partial successful result or internal trace.

## Frontend

New unframed section and sidebar anchor in the existing dashboard. Ukrainian form: capital, dates, asset checkboxes, percentage weights, explicit 100% total, fixed monthly policy and submit action. Empty initial form is not an investment recommendation. Loading disables edits; editing clears old results. Results are independent of unchanged DEMO fixtures: real values, return chart, FX, annualization availability, contributions, warnings, expandable rebalance history/daily values/source notes. All transport uses the existing client; runtime Zod validation rejects malformed financial responses. No browser financial formulas beyond percentage input/formatting.

## Tests and verification

Automated tests never use live data. Backend synthetic cases include manually checkable holdings drift and rebalance timing: 2,000 USD split 50/50 at prices 100/50 → holdings 10/20; prices 110/50 → 2,100 USD; prices 121/45 → 2,110 USD without a rebalance, versus 2,100 USD after a prior-close rebalance. Contributions sum to profit. Calendar tests independently cover MLK, Good Friday, June weekend, September holiday, DST and early close. Additional tests cover positive capital, invalid weights/duplicates/unsupported assets, no future prices or FX, older FX lookup, missing rows, current incomplete session, annualization, cache reuse and centralized errors.

Commands from repository root:

```sh
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.lock
(cd backend && .venv/bin/python -m pytest -q)
bunx vitest run --maxWorkers=2
bun run lint
# Production build is run by the Lovable harness, not manually in this environment.
```

Final observed results:
- Python **3.11.18** pinned dependencies: **132 passed**, 1 external Starlette/httpx deprecation warning.
- Python **3.13.18** same pinned dependencies: **132 passed**, same warning.
- Frontend: **48 passed**, 10 files. Recharts warns about zero jsdom layout in component tests; browser charts render normally.
- Lint: **0 errors, 7 existing fast-refresh warnings**.
- Harness build/typecheck: **build OK**; manual `bun run build` was not run under platform instructions.
- Real end-to-end Playwright: desktop 1158×889 and mobile 375×812 submitted the five-asset request, read returned amounts, rendered both return curves, inspected June/September rebalance dates, and cleared results after editing. No page runtime errors or horizontal overflow.
- A subsequent real pre-Bitcoin request returned a provider error, displayed honestly without real results while DEMO remained accessible. Specific missing-price failures are covered deterministically by API and frontend tests; the live provider returned an HTTP error rather than that specific code.
- Unconfigured preview validation/error was checked separately. Temporary localhost configuration was removed; the hosted preview still requires a separately deployed HTTPS Python origin in `VITE_API_BASE_URL` and a matching CORS allowlist.

## Known limitations / deferred work

Unofficial Yahoo availability/terms; revised adjusted data is not a vintage archive; fractional synthetic units are not brokerage trades; dividends treated via adjusted-close proxy, not cash ledger; raw fallback misses corporate actions; NBU historic publication time unverified; fixed 4-day stale disclosure heuristic; prior FX search limited by supported history capacity; one synchronous request and uniform Version 5 cache TTL; host-level concurrency/rate limiting remains deployment work. No authentication or persistence of backtest IDs/results. No tax, Monte Carlo, risk, stress, optimization, commissions, advanced FX attribution or Version 7 functionality.

## File inventory

Created: `backend/app/domain/calendar.py`, `portfolio_engine.py`; `services/alignment.py`, `backtest.py`; `schemas/portfolio.py`; backend tests `test_alignment.py`, `test_backtest_api.py`, `test_portfolio_engine.py`; frontend `features/backtest/configuration.ts`, `backtest-panel.tsx`, `backtest-results.tsx`; `lib/api/backtest-schema.ts`; tests `backtest-fixture.ts`, `backtest-configuration.test.ts`, `backtest-client.test.ts`, `backtest-panel.test.tsx`; this document; root `roadmap.md`.

Modified: backend `api/deps.py`, `api/v1/routes.py`, `main.py`, `policy.py`, `core/config.py`, `schemas/health.py`, `services/system_status.py`, `pyproject.toml`, `requirements.lock`, existing `tests/test_api.py`, `test_foundation.py`; frontend `lib/api/client.ts`, `types.ts`, `request-state.ts`, `lib/format.ts`, `routes/index.tsx`, `components/layout/app-shell.tsx`; `.gitignore`, README, architecture docs and AGENTS. No changes to source providers, demo fixtures, design tokens, package dependencies, generated route tree or Start bootstrap.
