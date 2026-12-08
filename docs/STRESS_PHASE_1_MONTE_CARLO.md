# Stress testing, phase 1 — Monte Carlo engine (backend only)

Model version `stress-1.0`. The frontend stress panel is unchanged and stays in DEMO mode.
Hypothetical shocks, historical crisis scenarios and tax are not part of this phase.

## Endpoint

`POST /api/v1/portfolio/stress-test`

| Field | Default | Rule |
|---|---|---|
| `allocations` | required | same schema and checks as the backtest (supported symbols, no duplicates, non-negative, sum to 1) |
| `initial_capital_uah` | required | > 0 |
| `estimation_start`, `estimation_end` | end = today, start = end − 5 years | not in the future, start ≤ end, within `MAX_HISTORY_DAYS` |
| `simulations` | 1 000 | 1 … 10 000 |
| `horizon_sessions` | 252 | 1 … 2 520 |
| `confidence` | 0.95 | strictly between 0 and 1 |
| `seed` | generated and returned | 0 … 2 147 483 647 |

Unknown fields (for example tax parameters) are rejected.

Response blocks: `metadata` (model version, seed, actual estimation range, observation count,
starting session, initial capital in UAH and USD, initial rate and its date, limits),
`coverage` (per asset and for USD/UAH), `model` (means, volatilities, correlation matrix, covariance
correction if any), `results` (percentile paths 5/25/50/75/95, final value and loss distributions,
VaR/CVaR in USD and UAH, average and tail attribution), `warnings`, `data_sources`, `methodology`
(limitations). Individual simulated paths are never returned.

## Data pipeline

1. Completed XNYS sessions of the requested window (`domain/calendar.py`).
2. One `MarketDataService` request per asset (Yahoo Finance) and for USD/UAH (NBU), with the existing
   validation and cache.
3. Coverage per factor on those sessions. A session is used only if every factor has an observation:
   same-session price for ETFs, previous completed UTC candle for BTC, latest NBU rate dated on or
   before the session. Nothing is filled; excluded sessions are listed in `coverage` and a warning.
4. The existing `services/alignment.align` builds the price and rate matrix on the common sessions.
5. Daily log returns are taken only between neighbouring sessions (no return spans a gap). At least
   252 return observations are required, otherwise `insufficient_history` (422).
6. The actual estimation range is the first and last common session; the last one is the starting
   session `t0`.

## Model

- Factors: log returns of every asset (USD) and log change of USD/UAH (UAH per 1 USD), one sample.
- Sample mean and covariance (n − 1), correlation, volatilities. Non-finite values, an asymmetric
  matrix or a factor without variance (`zero_variance_factor`) are errors, never repaired.
- `numpy.random.default_rng(seed)`, `l = μ + L z`, Cholesky `Σ = L Lᵀ`. Historical means are used as
  they are. Same inputs and seed give identical results; the result does not depend on block size.
- If Cholesky fails: eigenvalues below `λ_max · √ε` (ε = float64 machine epsilon) are raised to that
  floor, the matrix is rescaled to the original variances and Cholesky is retried. The repair is
  reported (`model.covariance_correction` and a `covariance_corrected` warning with the minimum
  original and corrected eigenvalue and the Frobenius norm of the change). A second failure is
  `invalid_covariance` (422).

## Valuation and rebalancing

Capital is converted with the existing `convert_uah_to_usd` at the NBU rate selected by the existing
alignment for `t0`. Holdings start from the target weights at `t0` prices. For each simulated session:
value the carried holdings, then, on the first XNYS session of a month, reset to target weights at
that close. No fees, no taxes. `domain/monte_carlo.value_paths` repeats the arithmetic of
`domain/portfolio_engine.run_backtest` in the same order; a test confirms equality within 1e-12.
The backtest engine is not modified.

**Starting holdings.** The simulation starts from the **target allocation weights** at `t0`, with the
request's UAH capital converted at the `t0` rate. It does not continue from the final holdings of a
historical backtest; that variant, described in the original text of `FINANCIAL_MODEL.md` §6, is not
implemented. `FINANCIAL_MODEL.md` §6 now carries a note stating the implemented behavior.

Future sessions come from `exchange_calendars` (`domain/session_projection.py`), because the backtest
calendar ends about one year ahead. Both calendars give identical sessions and identical rebalancing
dates for every starting session since 1993 (checked in the audit). Only dates are projected; no
future price or rate is read.

## USD and UAH

`V_UAH = V_USD · X`, the rate applied once. With `R_A = V_USD,T / V_USD,0 − 1`, `R_FX = X_T / X_0 − 1`:
price = `C · R_A`, exchange rate = `C · R_FX`, interaction = `C · R_A · R_FX`; their sum is the UAH
profit or loss of every simulation (tested to 1e-9). Reported as the mean over all simulations and over
the UAH tail; the tail total equals `−CVaR_UAH`.

## VaR and CVaR (`domain/tail_risk.py`)

Loss = initial value − final value (positive = loss, never clamped). VaR = empirical quantile of the
losses at the confidence level, linear interpolation (NumPy default), so
`VaR = initial − Q_{1−c}(final)`. CVaR = mean of losses ≥ VaR; the tail count is reported. Calculated
separately for USD (against initial USD capital) and UAH. Distribution standard deviation uses n − 1.

VaR is interpolated between two ordered losses, while CVaR averages actual simulations: every loss at
or above VaR. The tail therefore holds at most `(1 − c)·(S − 1) + 1` simulations (50 of 1 000 at 95%;
6 of 101, because VaR then equals an observed loss, which is included). With few simulations or a
very high confidence level the tail can be a single simulation, so CVaR equals the largest loss; a
`small_tail_sample` warning is returned whenever the tail holds fewer than 20 simulations.

A percentile path is the percentile of all simulations at each session, not one simulated path. The UAH
lines are percentiles of `V_USD · X` per simulation, not a product of percentiles. Their last points equal
the percentiles of the final distributions.

## Limits

| Limit | Value | Where |
|---|---|---|
| Default / maximum simulations | 1 000 / 10 000 | `policy.py` |
| Default / maximum horizon | 252 / 2 520 sessions | `policy.py` |
| Minimum return observations | 252 | `policy.py` |
| `simulations × horizon_sessions × (assets + 1)` | ≤ 16 000 000 | `STRESS_MAX_ELEMENTS` (env) |

A request above a limit gets 422 `stress_limit_exceeded` with the violated limit, requested and
maximum values; nothing is reduced. Simulation runs in blocks of about 1 000 000 factor values;
retained memory is about 16 bytes × simulations × (horizon + 1).

## Errors (existing envelope)

`validation_error`, `invalid_allocation`, `unsupported_symbol`, `invalid_date_range`,
`date_range_too_large`, `stress_limit_exceeded`, `missing_market_data`, `missing_exchange_rate`,
`insufficient_history`, `zero_variance_factor`, `invalid_covariance`, `numerical_instability` (all 422);
provider failures keep their existing codes (502, 503, 504).

## Tests

`tests/test_monte_carlo.py`, `tests/test_tail_risk.py`, `tests/test_stress_api.py` (mocked Yahoo and
NBU transports, no network). `tests/test_foundation.py::test_only_approved_endpoints_exist` now lists
the new endpoint.

## Not done in this phase

- Frontend integration. `GET /system/status` reports `monte_carlo` and `risk` (VaR / CVaR) as
  available when prices and NBU rates are configured; `tax`, `stress_scenarios` and `live_valuation`
  stay not implemented. `GET /health` is unchanged (`financial_engine: historical_backtesting`) because
  the frontend validates that field.
- The hosted backend must be redeployed before the endpoint exists there.
- A rate carried forward (no NBU rate dated on a session) yields a zero exchange-rate return, as the
  existing alignment rule prescribes; the count is in `coverage` (`carried_forward_sessions`).

## Audit (phase 1 final review)

- Fixed: `ProjectedXnysCalendar.sessions` raised when a range began on 1 January of a year divisible
  by five (not a session), which made a stress test with a starting session in such a January fail.
  The range is now clamped to the calendar's sessions; covered by a regression test.
- Added: `small_tail_sample` warning; regression tests for factor ordering, block counts, covariance
  correction through the endpoint, VaR interpolation edge cases and the status report.
- Runtime: the Docker image uses Python 3.13; `requirements.lock` pins NumPy 2.4.6 and
  exchange_calendars 4.13.4. The full suite passes on Python 3.13.18 and 3.11.18 with those versions,
  and both produce bit-identical simulations for the same seed. Results are reproducible for a fixed
  NumPy version; a different NumPy or exchange_calendars release may change draws or future holidays.
