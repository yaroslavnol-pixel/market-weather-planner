# Project specification

Restored in Phase 1 Part 1 from approved decisions in IMPLEMENTATION_PLAN.md, FINANCIAL_MODEL.md, DATA_POLICY.md and the 0.3 brief. No new requirements.

## Product

Investment Portfolio Modeling and Stress Testing Platform with Currency Risk and Taxation, for a Ukrainian investor holding USD assets.

## Functional scope

- **Configuration:** initial capital in UAH; historical date range; 3–6 distinct assets from the approved catalog (SPY, QQQ, GLD, TLT, BTC-USD — a sixth requires approval); nonnegative weights normalized to 100%; tax rate (default 23%); USD and UAH risk-free rates (default 0%); Monte Carlo settings (1,000 scenarios, 252 sessions, 95%, seed 42).
- **Historical backtest:** UAH→USD at the official NBU rate on the initial valuation date; fractional holdings; monthly rebalance on the first XNYS session after close, effective next session; USD, gross UAH and hypothetical net UAH series.
- **Analytics:** CAGR, annualized volatility, Sharpe, maximum drawdown for each series.
- **Scenarios:** correlated Monte Carlo including USD/UAH as a factor; percentile fan chart; final distribution; VaR/CVaR 95%.
- **Live:** lightweight current valuation, 60 s polling, manual refresh, timestamps, stale indicators; never reruns backtest or Monte Carlo.

Details: [FINANCIAL_MODEL.md](FINANCIAL_MODEL.md), [DATA_POLICY.md](DATA_POLICY.md), [ACCEPTANCE_CRITERIA.md](ACCEPTANCE_CRITERIA.md).

## Non-goals

Transaction costs, cash flows, tax lots/FIFO, legal tax advice, authentication, a database.

## Language

UI in Ukrainian; code and API fields in English.
