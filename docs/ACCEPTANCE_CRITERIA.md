# Acceptance criteria — stage 0.3

Measurable conditions for the final application. "BE test" = backend pytest; "FE test" = frontend automated test; "Manual" = documented manual check. Conventions are defined in [FINANCIAL_MODEL.md](FINANCIAL_MODEL.md) and [DATA_POLICY.md](DATA_POLICY.md).

## A. Portfolio configuration

| ID | Criterion | Verification |
|---|---|---|
| A1 | Initial capital is entered in UAH and labeled UAH. | FE test + Manual |
| A2 | \(C_{0,USD}=C_0/F_{t_0}\) using the official NBU rate eligible at \(t_0\); response reports the rate and its date. | BE test with fixed NBU fixture |
| A3 | User can select 3–6 distinct supported assets; fewer, more, duplicates or unsupported symbols are rejected. | FE test + BE validation test |
| A4 | Weights normalize to \(\sum w_i=1\) within the documented tolerance; negative, nonfinite or all-zero weights rejected. | BE test; FE preview test |
| A5 | Invalid inputs (capital ≤ 0, reversed dates, invalid tax/RF) show a clear Ukrainian message and are not submitted. | FE test |

## B. Historical backtesting

| ID | Criterion | Verification |
|---|---|---|
| B1 | Prices and FX are synchronized on XNYS sessions; BTC uses completed UTC candles; no backward fill. | BE fixture test with gaps |
| B2 | Rebalance occurs on the first XNYS session of each month, after close, effective next session; none at \(t_0\). | BE test checking holdings snapshots |
| B3 | \(V^{USD}_t=\sum q_{i,t}P_{i,t}\); value preserved at rebalance within tolerance. | BE hand-computed fixture |
| B4 | \(V^{UAH}_t=V^{USD}_tF_t\). | BE test |
| B5 | \(Tax_t=\max(0,V^{UAH}_t-C_0)\tau\), default \(\tau=0.23\); never deducted from holdings. | BE test (gain and loss cases) |
| B6 | Changing data after date \(t\) does not change any result at or before \(t\). | BE lookahead perturbation test |

## C. Performance analytics

| ID | Criterion | Verification |
|---|---|---|
| C1 | CAGR, volatility (ddof=1, √252), Sharpe (separate USD/UAH RF), MDD match reference values to 1e-9 relative. | BE reference tests |
| C2 | Undefined metrics return null + reason, never NaN/Infinity/0. | BE test + FE display test |
| C3 | USD, gross UAH and net UAH results appear separately and labeled. | Manual + FE test |

## D. Monte Carlo

| ID | Criterion | Verification |
|---|---|---|
| D1 | Factor matrix contains all selected assets plus USD/UAH. | BE test on matrix shape |
| D2 | Simulated log-return correlations approximate the historical matrix within a stated tolerance for large runs. | BE statistical test |
| D3 | Same inputs + seed + generator version give identical output. | BE test |
| D4 | \(VaR_{95}=N_{current}-Q_{0.05}(N_{final})\); CVaR = mean of losses ≥ VaR; tail count reported; no clamping. | BE test |
| D5 | Defaults: 1,000 scenarios, 252 sessions, 95%, seed 42. | BE + FE test |

## E. Live mode

| ID | Criterion | Verification |
|---|---|---|
| E1 | Every live value shows its data timestamp. | Manual + FE test |
| E2 | Quotes older than the agreed threshold are marked stale. | FE test with stale fixture |
| E3 | Polling every 60 s and manual refresh call only the live endpoint — no backtest request. | Network inspection (Manual) + FE test |
| E4 | Live refresh does not rerun Monte Carlo. | Same as E3 |

## F. Interface

| ID | Criterion | Verification |
|---|---|---|
| F1 | Key screens usable at 1280 px and 375 px widths. | Manual browser check |
| F2 | Every chart value comes from an API response field. | Code review + FE test |
| F3 | Every amount shows its currency; percentages are distinct from amounts. | Manual review |
| F4 | Loading, empty, error, stale states exist for each data view. | FE tests + Manual |
| F5 | No fabricated market results shown as actual results. | Code review |

## G. Engineering

| ID | Criterion | Verification |
|---|---|---|
| G1 | Backend unit tests exist for providers, accounting, tax, metrics, Monte Carlo, VaR/CVaR. | pytest run report |
| G2 | Frontend typecheck, lint and tests pass. | CI/run log |
| G3 | Frontend types match the backend OpenAPI schema. | Contract review/test |
| G4 | No secrets in frontend code or repository. | Repository scan |
| G5 | Known limitations documented (FINANCIAL_MODEL §8, DATA_POLICY). | Doc review |
