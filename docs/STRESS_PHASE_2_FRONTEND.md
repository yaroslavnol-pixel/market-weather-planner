# Stress testing — phase 2 (frontend integration, Version 9)

Connects the "Стрес-тестування" section to the existing backend endpoint
`POST /api/v1/portfolio/stress-test`. Frontend only: no backend file, route, schema, calculation or
deployment setting was changed. The backend contract (docs/STRESS_PHASE_1_MONTE_CARLO.md,
`backend/app/schemas/stress.py`) is the single source of truth.

## Responsibilities

| Backend (unchanged) | Frontend (this phase) |
| --- | --- |
| Market data, alignment, UAH→USD conversion | Form state and input usability checks |
| Monte Carlo simulation, percentiles, histograms | Request serialization |
| VaR, CVaR, probability of loss, attribution | Runtime validation of the response shape |
| Limits, validation and error codes | Formatting, charts, Ukrainian messages |

The browser never calculates a financial metric. The only arithmetic is display formatting, percent ↔
fraction conversion of inputs, and locating the histogram bin of a backend value for a chart marker.

## Files

- `src/lib/api/types.ts` — `StressTestRequest`.
- `src/lib/api/stress-schema.ts` — Zod schema of `StressTestResponse`; the TypeScript type is inferred
  from it. `isStressTestResponse` also rejects histograms whose edges do not match their counts and
  percentile paths shorter than the date axis.
- `src/lib/api/client.ts` — `runStressTest(input, signal?)` on the existing central client (same base
  URL, error envelope and `ApiError` kinds; 120 s timeout).
- `src/lib/api/request-state.ts` — Ukrainian messages for the stress error codes.
- `src/features/scenarios/configuration.ts` — form values, validation, request builder.
- `src/features/scenarios/stress-test-panel.tsx` — form, run control, states.
- `src/features/scenarios/stress-results.tsx` — result tiles and tables.
- `src/features/scenarios/scenario-charts.tsx` — percentile fan and final-value histogram.
- Tests: `src/test/stress-settings.test.ts`, `stress-client.test.ts`, `stress-panel.test.tsx`,
  fixture `stress-fixture.ts` (test-only, backend shape).

## Request

| Form field | API field | Rule checked in the form |
| --- | --- | --- |
| Assets and shares (%) | `allocations[].symbol`, `weight` (fraction) | approved symbols, no duplicates, each ≥ 0, total exactly 100% |
| Капітал (UAH) | `initial_capital_uah` | finite, > 0 |
| Кількість симуляцій | `simulations` | integer 1–10 000 (options 500 / 1 000 / 5 000 / 10 000) |
| Горизонт (сесій) | `horizon_sessions` | integer 1–2 520 |
| Рівень довіри (%) | `confidence` (fraction) | > 0 and < 100 (options 90 / 95 / 99) |
| Seed | `seed` | empty (omitted; backend generates and returns one) or integer 0–2 147 483 647 |

`estimation_start` / `estimation_end` are not sent: the backend default applies (five years up to the
latest completed session). The combined limit `simulations × horizon × (assets + 1)` is a server
setting and is enforced only by the backend.

## States

- Initial: explanatory text, no results, no request. Opening the page sends nothing for this section.
- Loading: form disabled, button "Симуляція виконується…", status line. A second submission while a
  request runs is ignored.
- Success: results from the response; the button becomes "Запустити ще раз".
- Failure: Ukrainian message chosen by error code; structured details are shown only for
  `stress_limit_exceeded` (requested vs. maximum), `insufficient_history` (observations) and
  `missing_market_data` (symbols). Raw server messages and internal details are not shown.
- Failure after an earlier success: the earlier result stays, relabelled as the previous result, with
  a notice that the latest run failed.

Handled codes: `validation_error`, `invalid_allocation`, `unsupported_symbol`,
`stress_limit_exceeded`, `insufficient_history`, `missing_market_data`, `missing_exchange_rate`,
`zero_variance_factor`, `invalid_covariance`, `numerical_instability`, `invalid_date_range`,
`date_range_too_large`, `provider_*`, `internal_error`, plus client kinds `network`, `timeout`,
`not_configured`, `invalid_response`.

## Displayed results

Initial capital (UAH / USD, NBU rate and date, target shares); VaR and CVaR with their share of the
initial value and tail size, probability of loss — each in USD and UAH; final-value mean, standard
deviation, minimum, maximum and every returned percentile in both currencies; price / exchange-rate /
interaction attribution for all simulations and the UAH tail; simulation assumptions (simulations,
horizon and its dates, confidence, estimation window, observations, seed, rebalancing, model,
providers, calculation time); data coverage per factor; warnings.

Charts (Recharts, USD / UAH switch): percentile fan from `results.percentile_paths`, histogram from
`results.final_value_*.histogram` with start and median markers.

## Known limitations

- Individual simulation paths are not returned by the backend, so none are drawn.
- Not displayed: loss-distribution percentiles and histogram, the factor model (means, volatilities,
  correlation matrix), data-source retrieval details, and the methodology limitation texts (English).
- The estimation window cannot be chosen in the form.
- The former tax-rate slider was removed: the endpoint has no tax parameter.
- Allocation validation mirrors `features/backtest/configuration.ts` instead of importing it, because
  features must not import each other and the backtest module was left untouched.
- The stress demo fixtures (`demoFan`, `demoDistribution`, `demoRiskMarkers`) were deleted; the other
  demo sections and `DemoLabel` are unchanged.
