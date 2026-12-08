# Architecture

Current through Version 6; historical stage documents remain unchanged.

```text
[Browser] -- TanStack Start / React frontend (Lovable)
     |  HTTPS REST /api/v1 (JSON)
     v
[Python 3.11+ FastAPI service] (deployed separately, not on Lovable hosting)
     |-- Yahoo Finance chart API (httpx), NBU official API
     |-- Atomic JSON file cache (Version 5)
     '-- NumPy engine: historical holdings, monthly rebalancing, USD/UAH returns
          XNYS exchange_calendars + dedicated time-series alignment
```

- The frontend handles input usability validation and visualization only; see [FRONTEND_ARCHITECTURE.md](FRONTEND_ARCHITECTURE.md).
- The backend is the single authoritative financial engine; no JavaScript, server-function, Edge Function or database substitute.
- The contract is the backend's OpenAPI schema; frontend types mirror it.
- Provider credentials exist only in the backend.
- Phases and dependencies: [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

Version 6: HTTP → BacktestService → existing MarketDataService/cache + alignment → pure portfolio engine → Pydantic DTOs. Frontend backtest module only validates input and displays API results; tax, Monte Carlo and risk remain future work. See [Version 6 report](VERSION_6_PORTFOLIO_BACKTESTING.md).
