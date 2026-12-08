# Version 8 — Risk & Drawdown Analysis

Computed in `backend/app/domain/risk.py` from the backtest valuation series (USD and UAH separately); the portfolio engine, return and rebalancing logic are unchanged.

- Returns: simple session-to-session returns of portfolio value (XNYS sessions).
- Annualization: 252 sessions per year.
- Volatility: sample std (ddof = 1) × √252.
- Sharpe: (mean − rf/252) × 252 / volatility; rf = 0% per year (assumption: no single risk-free rate fits both USD and UAH).
- Sortino: (mean − MAR/252) × 252 / downside deviation; downside deviation = √mean(min(r − MAR/252, 0)²) × √252 over all periods; MAR = 0%.
- Drawdown: V_t / running peak − 1. Max drawdown peak = first session of the running peak before the trough; recovery = first later session with value ≥ that peak. Not recovered → `recovered: false`, recovery fields null.
- Fewer than 20 returns, zero volatility or no downside → metric null with a reason in `unavailable_reasons`.
