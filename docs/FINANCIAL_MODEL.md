# Financial model — stage 0.2

## Status, scope and architecture review

This document specifies future behavior only. It implements no calculations, endpoints, provider connections, database tables, frontend components, charts or financial results.

Reviewed source: `pixel-perfect-replica-main.zip`, including its `AGENTS.md`, `docs/architecture.md`, README, and foundation policy. The requested `docs/PROJECT_SPEC.md` and uppercase `docs/ARCHITECTURE.md` are absent from that archive; the lowercase architecture document supplies the available product definition. The current Lovable checkout is a scaffold, not the archived application; no application code is imported or changed in this phase.

Preserve the source architecture: TanStack Start/React frontend, one independently deployed Python/FastAPI service, versioned HTTPS REST, and backend-only providers and numerical calculations using pandas and NumPy. Frontend responsibilities are input usability validation and visualization of backend results, not financial calculations. Proposed contracts remain distinct from implemented endpoints.

**Resolved capital convention:** the user confirmed initial capital in UAH, replacing initial USD capital in the source's planned backtest request. The future backtest request must accept the original UAH investment; initial USD capital is derived using the eligible official NBU USD/UAH rate at the initial valuation date. The UAH construction below is confirmed. This documentation supersedes the prior planned capital-input convention only; no implemented request schema or transport is changed.

## 1. Notation and inputs

- \(C_0\): original investment in UAH, strictly positive.
- \(P_{i,t}\): normalized adjusted USD valuation price for asset \(i\) on valuation date \(t\).
- \(F_t\): official NBU exchange rate, UAH per one USD, strictly positive.
- \(q_{i,t}\): fractional holdings carried into valuation session \(t\).
- \(w_i\): normalized nonnegative target allocation.
- \(\tau\): hypothetical tax rate, default \(0.23\).
- \(t_0,t_T\): first and last actual eligible valuation dates.

Inputs are initial investment, requested start/end dates, selected assets, target weights and tax rate. Portfolio size is 3–6 distinct assets. Initially supported symbols are SPY, QQQ, GLD, TLT and BTC-USD, so only 3–5 distinct assets are currently feasible; the sixth slot requires a future approved asset, not duplicates or an invented symbol.

Reject negative or nonfinite weights and a zero total weight. For valid raw weights \(a_i\), normalize as

\[
w_i=\frac{a_i}{\sum_j a_j},\qquad w_i\geq0,\qquad\sum_iw_i=1.
\]

Allocations are exactly 100% mathematically. Finite-precision implementations must use an explicitly documented residual/tolerance policy; display rounding must never change holdings. Selected assets with zero allocation remain selected factors under the requested simulation specification. Reject nonpositive/nonfinite capital, unsupported/duplicate symbols and reversed dates. Tax-rate bounds and operational input caps require approval before implementation; they are not invented here.

## 2. Initial construction

Under the confirmed UAH-input convention, choose the first eligible XNYS valuation date on or after the requested start date and within the requested end date. Eligibility requires valid completed prices for every selected asset and an eligible official FX rate under [the data policy](DATA_POLICY.md). Report the requested and actual analysis periods and any skipped initial sessions with diagnostics. If no eligible date exists, return an explicit unavailable result.

At the completed valuation close:

\[
C_{0,USD}=C_0/F_{t_0},\qquad
A_{i,0}=C_{0,USD}w_i,\qquad
q_{i,0}=A_{i,0}/P_{i,t_0}.
\]

Fractional shares/units are permitted. Initial valuation equals \(C_{0,USD}\) in USD and \(C_0\) gross/net in UAH; no pre-construction return is attributed to the portfolio. Closing observations at \(t_0\) establish holdings for subsequent sessions. Initial construction already establishes the target allocation: do not redundantly rebalance at \(t_0\), even if it is the first XNYS session of a month.

## 3. Monthly close-based rebalancing

Use the XNYS calendar. Rebalance on the first XNYS trading session of each calendar month, including in simulated future paths. Determine this session from the calendar, not from the first available data row.

Execution order at rebalance session \(t\):

1. Carry the existing holdings into the session.
2. Obtain its completed closing valuation prices.
3. Value the portfolio using those existing holdings: \(V^{USD}_t=\sum_i q_{i,t}P_{i,t}\).
4. Calculate target values \(A^{target}_{i,t}=w_iV^{USD}_t\).
5. Calculate replacement holdings \(q_i^{new}=A^{target}_{i,t}/P_{i,t}\).
6. Apply replacement holdings beginning with the next valuation session.

Thus the return on \(t\) belongs to pre-rebalance holdings. Store both the holdings used to value the session and the post-close holdings snapshot. Rebalancing preserves value before transaction costs:

\[
\sum_iq_i^{new}P_{i,t}=V^{USD}_t.
\]

Fees, commissions, spreads and slippage are excluded. There are no tax withdrawals or cash flows during rebalancing. Missing rebalance prices are a blocking diagnostic, not permission to silently shift the scheduled execution or fill a price.

## 4. Historical valuation and hypothetical tax

For each eligible date:

\[
V^{USD}_t=\sum_iq_{i,t}P_{i,t},\qquad
V^{UAH}_t=V^{USD}_t F_t,
\]

\[
Tax_t=\max(0,V^{UAH}_t-C_0)\tau,\qquad
V^{Net}_t=V^{UAH}_t-Tax_t.
\]

Maintain three independent series: USD, gross UAH and hypothetical net UAH. USD performance and FX movements are independent contributors to UAH results.

Default \(\tau=0.23\) represents a simplified 18% personal income tax plus 5% military levy assumption. Tax is a hypothetical liquidation estimate measured against the **original UAH investment**, not against the most recent rebalance or the start of the forecast. Apply it only to positive appreciation; losses generate no modeled tax credit.

Never deduct hypothetical tax from holdings, treat rebalancing as taxable, implement FIFO/tax lots, or introduce transaction-level accounting in this model. It is not a complete legal implementation of Ukrainian taxation or tax advice. Future UI must distinguish hypothetical liquidation tax from paid tax; no UI is implemented now.

Retain numerical precision internally. Round only for display and API serialization; never feed rounded serialized numbers back into accounting. Exact serialization precision remains a future schema decision.

## 5. Performance metrics

Compute each metric independently on each of the three valuation series \(X_t\), using its actual first and last eligible dates.

### CAGR

\[
Y=\frac{\text{elapsed calendar days}(t_0,t_T)}{365.25},\qquad
CAGR=(X_T/X_0)^{1/Y}-1.
\]

Require positive starting/ending values and positive elapsed time; otherwise return an unavailable metric with a reason, not zero.

### Annualized volatility

\[
r_t=X_t/X_{t-1}-1,\qquad
\sigma_{ann}=\operatorname{std}(r_t,ddof=1)\sqrt{252}.
\]

The 252 factor is a trading-session annualization convention, not a statement that every calendar year has exactly 252 XNYS sessions. Require at least two valid returns for sample standard deviation. Missing sessions must not be collapsed into apparently one-session returns.

### Sharpe ratio

Separate annual effective risk-free rates \(RF_{USD}\) and \(RF_{UAH}\), both default 0%. Use the USD rate for USD and the UAH rate for both UAH series. Require finite annual rates greater than \(-1\).

\[
rf_d=(1+RF)^{1/252}-1,\qquad
Sharpe=\frac{\operatorname{mean}(r_t-rf_d)}{\operatorname{std}(r_t-rf_d,ddof=1)}\sqrt{252}.
\]

Insufficient returns or zero excess-return volatility produce an unavailable Sharpe with a reason. A finite zero volatility itself remains a valid volatility result.

### Maximum drawdown

\[
Peak_t=\max_{s\leq t}X_s,\qquad
DD_t=X_t/Peak_t-1,\qquad
MDD=\min_tDD_t.
\]

Preserve the negative drawdown series internally. Dashboard magnitude may be displayed as \(-MDD\). A single valid observation has drawdown zero but cannot support CAGR/volatility/Sharpe. Undefined metrics serialize as null plus a diagnostic, never NaN, infinity or fabricated values.

## 6. Correlated Monte Carlo specification

> **Implemented behavior — `stress-1.0` (stress testing phase 1).** The paragraphs of this section are
> the original specification. Where the implementation differs, this note is authoritative; full
> details are in [STRESS_PHASE_1_MONTE_CARLO.md](STRESS_PHASE_1_MONTE_CARLO.md).
>
> - **Starting holdings.** The simulation does **not** continue from the final holdings of a historical
>   backtest. It starts at `t0`, the last valid session of the estimation window: the UAH capital of the
>   request is converted to USD at the NBU rate applicable to `t0` and allocated to the **target
>   weights** at `t0` prices. `t0` is the initial allocation and never a rebalancing event. Continuing
>   from backtest holdings, as described below, is not implemented.
> - **Estimation window.** Requested explicitly or defaulting to five years ending today; at least 252
>   complete return observations are required (not 60). The actual range and count are returned.
> - **Seed.** Optional; when omitted a seed is generated and returned (there is no fixed default of 42).
> - **Tax.** No net-of-tax values: USD and gross UAH only.
> - **Decisions that were pending below and are now fixed:** sample standard deviation and covariance
>   use n − 1; quantiles use linear interpolation between order statistics (NumPy default); the generator
>   is `numpy.random.default_rng` (PCG64); a covariance matrix that fails Cholesky is repaired by an
>   eigenvalue floor of λmax·√ε with the original variances restored, and the repair is always reported
>   (it is never silent, and a second failure is an error).

Defaults: 1,000 scenarios, 252 future XNYS sessions, 95% confidence, random seed 42. Simulate all selected assets and USD/UAH as a distinct jointly correlated factor. Do not assume FX independence.

From synchronized, consecutive valid historical sessions:

\[
\ell_{i,t}=\ln(P_{i,t}/P_{i,t-1}),\qquad
\ell_{FX,t}=\ln(F_t/F_{t-1}).
\]

Construct an \(n\times d\) matrix, \(d\) being selected assets plus FX. Require at least 60 complete multivariate **return observations**, preferably at least 252; 60 returns need at least 61 synchronized price observations. All factors share the same accepted return rows. Do not infer rows across unexplained missing sessions or estimate each pair on different samples. Calibration range selection remains an unresolved configuration decision; always report the actual range and observation count.

Estimate sample mean \(\mu\) and sample covariance \(\Sigma\) with denominator \(n-1\). Check finiteness, symmetry and positive definiteness before Cholesky:

\[
\Sigma=LL^T,\quad Z\sim N(0,I_d),\quad
\ell_{k,t}=\mu+LZ_{k,t}.
\]

Here vectors are columns; a row-vector implementation must use the corresponding transpose. Draw independent normal vectors across scenarios and sessions, then correlate within each session. Historical log-return means are used directly: do not add an undocumented geometric-Brownian drift correction.

\[
P_{i,k,t+1}=P_{i,k,t}\exp(\ell_{i,k,t+1}),\qquad
F_{k,t+1}=F_{k,t}\exp(\ell_{FX,k,t+1}).
\]

Initialize prices and FX at the latest completed eligible backtest valuation and quantities from its actual final **post-close** holdings snapshot. If the final historical session rebalanced, its replacement holdings apply on the first forecast session; do not rebuild target holdings or apply a second initial rebalance.

Future dates are the next 252 XNYS sessions. Simulated BTC returns are XNYS-to-XNYS returns calibrated on the synchronized series; do not separately add weekend shocks or annualize this factor by 365. Apply the same monthly close-based rebalance execution per scenario, including path-specific target values and quantities.

Calculate USD, gross UAH and hypothetical net UAH for every scenario/date. Net values are reporting overlays using original \(C_0\); final scenario tax also uses \(C_0\). Never withdraw tax during path evolution.

Output daily 5th, 25th, 50th (median), 75th and 95th percentiles for each series, including a clearly labeled historical starting point. For each final distribution also output mean, standard deviation and those five percentiles. A standard-deviation denominator, quantile interpolation method, RNG algorithm/version and singular-covariance policy must be finalized before numerical implementation. Without an approved covariance repair policy, report Cholesky failure rather than silently adding jitter, dropping factors or assuming independence. Seed alone does not guarantee reproducibility across changed generators, dependencies or inputs.

## 7. VaR and CVaR

> **Implemented behavior — `stress-1.0`.** There is no tax model yet, so losses are measured on gross
> values, separately in USD (against the initial USD capital) and in UAH (against the initial UAH
> capital): `Loss = initial − final`. The quantile convention and the tail rule below are implemented
> as written; the tail count is reported and a tail of fewer than 20 simulations carries a warning.

Let \(N_{current}\) be the current hypothetical net UAH value at the historical/simulation boundary, and \(N_{k,final}\) the scenario's final hypothetical net UAH value under the same original-capital tax convention.

\[
Loss_k=N_{current}-N_{k,final},\qquad
VaR_{95}=Q_{0.95}(Loss)=N_{current}-Q_{0.05}(N_{final}),
\]

\[
CVaR_{95}=\operatorname{mean}\{Loss_k:Loss_k\geq VaR_{95}\}.
\]

Use a consistent quantile convention so the stated equivalence holds. Include losses at or above VaR in the tail; ties/interpolation can make the included count differ from exactly 5% of scenarios. Report that count. Do not replace the prescribed threshold tail with an undocumented fixed-count selection.

Report UAH amounts and percentages \(100\,VaR_{95}/N_{current}\) and \(100\,CVaR_{95}/N_{current}\). A nonpositive/invalid reference makes percentage results unavailable with a reason. Do not silently clamp negative VaR or CVaR to zero: a negative loss indicates a gain. These estimates apply to the specified forecast horizon and stochastic model, not guaranteed maximum losses or one-day losses.

## 8. Assumptions, limitations and remaining decisions

- No transaction costs, execution frictions, contributions, withdrawals or transaction-level taxes.
- Adjusted-price returns represent an abstract adjusted-price/total-return-style unit model. Quantities based on adjusted prices are not necessarily broker-share counts; dividends/splits must not be separately credited on top of already adjusted series. Provider adjustment behavior requires verification.
- Constant historical mean/covariance and Gaussian log-return shocks omit fat tails, structural changes, policy shocks and time-varying volatility. Simulated FX is stochastic, not a forecast of NBU policy.
- Historical adjusted data may reflect later corporate-action revisions; a current download is not guaranteed point-in-time data. The limitation is explicit in the data policy.
- Pending: configurable tax/input limits; serialization precision; provider adjustment semantics and usage rights. Decided for `stress-1.0` (see the note in §6): calibration-window selection, quantile method, final-distribution standard-deviation convention, covariance repair policy, random generator. The weight residual tolerance was fixed in Version 6 (`policy.py`).
- Exact NBU intraday publication times may be unavailable; end-of-UTC-day valuation is a documented daily information convention, not proof of historical intraday tradability.

No financial functionality has been implemented or verified by this documentation phase.