# Portfolio Lab — audit, development and verification report

**Date:** 8 December 2026

**Ready:** Preserved financial engine, redesigned Ukrainian analytical workspace, real-data historical backtesting, shared-snapshot strategy comparison, Monte Carlo, hypothetical shocks, and a limited 2025 realized-profit tax estimate are implemented and locally verified.

**Still needed:** Redeployment of the updated service, permitted preview/published origins, `DEMO_MODE=false`, and production verification. The confirmed service address is now the frontend default. This is not a complete production migration.

## 1. What was found in the archive

The archive contained 209 entries, approximately 964 KB expanded, including React 19, TanStack Start/Router/Query, Tailwind, shadcn controls, React Hook Form/Zod/Recharts dependencies, a separate Python FastAPI engine, Yahoo Finance/NBU providers, XNYS calendar logic, JSON market-data cache, Render/Railway deployment configuration, documentation and tests.

No database, accounts, authentication, saved user portfolios, user-record exports, payments, email integrations, uploads, webhooks or scheduled jobs were detected in the implementation. No database or identity migration was therefore performed. A sensitive `.env` was excluded from import; no secret values were copied into application code.

The target's TanStack versions and hosting bootstrap were retained. The original financial modules and existing REST paths were preserved, with surgical fixes and additive endpoints. Python continues to be authoritative for financial calculations and data retrieval; it requires a separate deployment and cannot run inside the published frontend's hosting environment.

## 2. Existing functionality verified

| Capability | Actual status |
|---|---|
| UAH capital, supported asset selection, long-only weights totaling 100%, fractional units | Implemented and tested locally |
| Yahoo historical prices and official NBU historical rates | Implemented; real provider path verified |
| XNYS completed-session calendar, holidays, first-session monthly rebalancing | Implemented and regression-tested |
| USD and gross-UAH valuation/return series | Implemented and tested |
| CAGR, sample annualized volatility, Sharpe, Sortino | Implemented and tested; CAGR reporting gated at 365 days; insufficient metrics explicitly unavailable |
| Drawdown magnitude, peak/trough/recovery and daily series | Implemented and tested |
| Correlated Monte Carlo, percentile bands, final histograms, VaR/CVaR, currency attribution | Implemented; controlled tests and real-data browser run passed |
| Full legal taxation, transaction lot accounting and tax-adjusted historical portfolio | Not implemented in the archive; still not a complete legal model |
| Strategy comparison and instantaneous shocks | Missing in archive; added and verified locally |
| Current live portfolio valuation/trading | Not implemented; the platform remains analytical |

## 3. Verified defects corrected

Six added regression cases failed before the fixes, then passed:

1. A cache document containing valid JSON `[]` caused an uncaught error; it is now treated as an invalid cache miss.
2. A timezone-naive cache timestamp caused invalid timestamp arithmetic; it is now rejected safely.
3. Empty cached price observations caused indexing failure; the provider is now queried again.
4. Empty cached FX observations caused indexing failure; the provider is now queried again.
5. Current-day price bars could be cached intraday and later reused as final observations; current-day price requests now bypass both cache reads and writes. Daily source endpoints may still expose provisional today's bars, while historical backtesting excludes unclosed sessions.
6. An end-on-rebalance backtest returned post-close asset values with pre-rebalance weights; ending weights now reconcile to post-close asset values.

Insufficient-history diagnostics now also explain unavailable downside deviation. The source typography merge configuration was restored so custom heading-size classes do not disappear.

## 4. New functionality

### Shared-snapshot strategy comparison — implemented and tested locally

Two to four editable strategies share capital, dates, currency, rebalancing and one in-memory source-data snapshot. A common asset union retains zero-weight factors so session alignment and price basis cannot diverge. All strategies share one clock/calendar. The frontend rejects incompatible returned conditions. The comparison displays historical UAH return charts and final value, total/annualized return, drawdown, volatility, Sharpe, Sortino and FX change. Provider warnings remain visible. Configurations are examples, not recommendations.

New endpoint: `POST /api/v1/portfolio/compare`.

### Instantaneous hypothetical shocks — implemented and tested locally

Selected price changes and a UAH-per-USD exchange-rate change apply to post-close holdings from a freshly recalculated historical backtest. Results are explicitly hypothetical, not historical prices or predictions. No interim trading, rebalancing, costs or tax is modeled.

New endpoint: `POST /api/v1/portfolio/scenario`.

### Preliminary realized-profit tax estimate — implemented and tested within limited scope

The calculator accepts completed securities disposals in 2025, original operation IDs, acquisition/disposal dates, proceeds and documented acquisition costs already expressed in UAH. Duplicate disposal IDs are rejected. Gains and losses are aggregated across the supplied year before applying rates. Unrealized appreciation and total portfolio value are not taxable inputs in this model.

New endpoint: `POST /api/v1/portfolio/tax-estimate`.

It is not a complete legally accurate Ukrainian tax filing system. See section 7.

## 5. UI/UX completed

- Charcoal/near-black institutional workspace, restrained mint/amber accents, subtle surface differences and borders.
- IBM Plex Sans/Mono typography, compact controls, tabular financial numerals, restrained radii.
- Separate overview, backtest, comparison, currency, stress, hypothetical scenario, tax and data/settings pages with unique metadata.
- Real-result overview and currency charts, actual ending allocation, risk metrics and data-source status.
- Synthetic overview/tax figures no longer appear in production-facing pages. Archived illustrative modules remain isolated and are not used by the new workspace.
- Clear unavailable states rather than fabricated numbers; existing validation/loading/error/warning states retained.
- Mobile navigation and tested desktop/tablet/mobile layouts; no horizontal page overflow in the verified 1440-, 768- and 390-pixel overview views.
- Service connection testing, valid-URL checks and a session-only connection option; permanent connection still requires deployment configuration.

## 6. Mathematical models preserved or added

**Historical portfolio:** initial USD capital = UAH capital / eligible initial NBU rate; fractional holdings = allocated USD / price. Existing holdings value each session before any close-based rebalance. New holdings affect subsequent sessions. Gross UAH = current USD value × that session's eligible historical FX rate.

**Returns and risk:** simple session returns; volatility uses sample standard deviation (`ddof=1`) × sqrt(252). Existing Sharpe uses arithmetic annual risk-free-rate conversion `rf/252`; existing Sortino uses squared negative shortfalls over all periods and the existing MAR convention. Defaults are zero. These models were preserved, not silently replaced. CAGR uses elapsed calendar days and 365.25, but is reported only for periods of at least 365 days. Drawdown is value / running peak − 1.

**Monte Carlo:** joint asset and FX log-return sample means/covariance; multivariate normal shocks correlated by Cholesky; exponential price/FX evolution; disclosed covariance repair when needed; monthly close-based rebalancing. The engine starts a new target-weight investment at the end of the estimation window, not a continuation of historical ending holdings. Minimum calibration is 252 complete return observations. NumPy PCG64 seed and methodology assumptions remain visible. VaR is an interpolated loss quantile; CVaR is the mean of observations at or above the threshold, with tail-count warnings.

**Instant shock:** shocked USD = sum(ending asset USD value × (1 + selected asset shock)); shocked UAH = shocked USD × baseline FX × (1 + FX shock). No duplicate FX application.

## 7. Tax assumptions, sources and limitations

Official State Tax Service guidance supports the default **18% PIT + 5% military levy for income received in 2025**. The preliminary model does not extend these rates to all historical years or claim complete 2026 legal verification.

- Investment income guidance: https://tr.tax.gov.ua/media-ark/news-ark/930994.html
- 2026 declaration campaign, rates applicable to 2025 income: https://tax.gov.ua/deklaratsiyna-kampaniya-2026/stavki-podatku-na-dohodi-fizichnih-osib-ta-viyskovogo-zboru

Model: annual realized profit = sum(proceeds UAH − documented cost UAH); taxable estimate = max(annual realized profit, 0). PIT and levy are each applied once. Rates are editable but edited values are assumptions, not verified law.

The user must include all relevant realized disposals, including actual rebalancing sales, and must supply correct cost basis for the sold quantity and historical operation-currency conversion. The model does not verify receipts, automatically fetch operation FX, match FIFO/lots, import broker transactions, calculate dividends, crypto tax, foreign credits, exemptions, loss carry-forward or generate a declaration. Rebalancing in the historical simulator being gross of tax does not mean actual sales are legally exempt. No tax is deducted from historical or simulated holdings, and comparative after-tax strategies remain incomplete.

Controlled check: 120,000 UAH proceeds minus 100,000 UAH cost → 20,000 UAH profit → 3,600 UAH PIT + 1,000 UAH levy = 4,600 UAH. A 10,000 UAH loss offsets the gain before applying rates; a net loss produces no tax or modeled refund.

## 8. Tests and actual results

- Original Python suite before modifications: **227 passed**, 24 dependency deprecation warnings.
- Audit regression suite before fixes: **6 failed**, confirming the reported defects.
- Final Python suite: **254 passed**, 24 dependency warnings; no failing tests.
- Initial imported frontend suite: **77 passed, 1 failed**; existing typography merge incompatibility was corrected.
- Final frontend suite: **87 passed in 15 files**.
- Hosting compile/typecheck signal: **build OK** after final application changes. No manual production build was run.
- Browser runtime: **no page errors** during the verified flows.
- Python 3.13 was used with isolated installed dependencies. Exact installed versions are recorded in `backend/requirements.verified.txt`. The original lockfile is retained; exact-lock installation and production Docker execution were not separately verified.

### Real-provider browser evidence

1. Yahoo Finance/NBU backtest, SPY 100%, 100,000 UAH, 2–31 January 2024: final gross value **101,788.6751 UAH**; USD return **2.1644%**; UAH return **1.7887%**. The overview read back the backend result, not fixture data.
2. Same-window comparison: SPY 100% vs SPY 60% / TLT 40%; final values displayed **101,789 UAH** and **100,257 UAH**; FX change matched in both.
3. Scenario on that real SPY baseline: price −20% and UAH-per-USD rate +10% → UAH change **−12%** and displayed value **89,574 UAH**.
4. Tax form → Python estimate → visible **4,600 UAH** result using the controlled transaction above.
5. Real-data Monte Carlo: SPY 100%, 100,000 UAH, 1,000 scenarios, 20 future XNYS sessions, 95% confidence, seed 42; estimation covered 1,252 complete returns. Percentiles, histograms, VaR/CVaR and data-quality warnings rendered from the actual backend response.

## 9. Frontend/backend connection

**Local integration: successful and verified.** The running app connected through its settings form to the locally running Python service and exercised backtesting, comparison, tax estimation, shocks and Monte Carlo end to end.

**Published integration: configured, but blocked.** The owner confirmed `https://investment-portfolio-backend-xr90.onrender.com`, now the frontend's public default (deployment and session overrides remain available). Live health and OpenAPI checks succeeded. Browser testing reproduced blocked cross-origin access, and the response to the preview origin lacked `Access-Control-Allow-Origin`. The live API is missing comparison, scenario and tax-estimate endpoints; system status reports `demo_mode: true`. See `BACKEND_DEPLOYMENT.md` for the exact Render changes. Thirteen targeted frontend tests passed after configuring the address; the preview compilation signal was `build OK`. Analytical production flows remain unverified until those external changes are made.

## 10. Remaining work and concrete next actions

1. **Production connection — pending Render changes.** Deploy the updated Python code to the existing service, allow preview/published origins in `FRONTEND_ORIGINS`, set `DEMO_MODE=false`, then verify the same flows from the public frontend.
2. **Complete tax accounting and after-tax strategy comparison — partial.** Broker transaction import, historical operation FX, lot/cost matching, all relevant legal-year rules, exemptions, dividends/crypto and credits require further implementation and legal review; none are represented as complete.
3. **Forecast continuation — not implemented.** Existing Monte Carlo starts a new target-weight investment rather than historical ending holdings; this is explicit and preserved.
4. **Extended scenario analysis — partial.** Instant asset/FX shocks work; hypothetical allocation changes, volatility shocks and historical crisis replay are not implemented.
5. **Saved portfolios/accounts/live valuation — not implemented.** Not present in the source; no replacement fake persistence or mock account features were added.
6. **Production operations — pending.** Exact source-lock/container validation, provider licensing/terms review, deployment capacity/rate limiting, cold-start timeout checks, and wider public-route verification remain operational tasks.

Financial correctness and truthful status take precedence over an appearance of completeness. The code development and local verification are complete within the described scope; the full production migration and full legal tax model are not.
