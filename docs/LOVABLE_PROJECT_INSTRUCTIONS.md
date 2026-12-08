# Lovable Project Instructions

Copy the block below into Lovable → Project Settings → Project Instructions. Kept under 8,000 characters.

```text
PROJECT: Investment Portfolio Modeling and Stress Testing Platform with Currency Risk and Taxation.
Authoritative docs: docs/FINANCIAL_MODEL.md, docs/DATA_POLICY.md, docs/IMPLEMENTATION_PLAN.md, docs/ACCEPTANCE_CRITERIA.md. Read the relevant ones before each stage.

A. DEVELOPMENT APPROACH
- Inspect existing files before editing.
- Preserve the approved architecture and financial model.
- Implement only the currently requested phase/part. Never start the next part automatically.
- Avoid unnecessary refactoring and unrelated changes.
- At the end of each stage, report changed files and clearly list incomplete functionality.

B. FRONTEND ARCHITECTURE
- TypeScript, React, TanStack Start; follow the existing file-based route structure.
- Prefer small reusable components; shared design tokens in src/styles.css.
- All backend calls go through one centralized, typed API service layer; base URL from environment configuration, never hard-coded.
- Do not duplicate financial logic in the frontend.
- Consistent styling, responsive layouts.

C. FINANCIAL INTEGRITY
- Never calculate financial metrics (valuations, returns, tax, CAGR, volatility, Sharpe, drawdown, simulations, VaR/CVaR, normalization results used for accounting) in React.
- Frontend may only check input usability (required, numeric, ranges, 3–6 assets, nonnegative weights) and display a weight preview labeled as a preview; the backend result is authoritative.
- Never fabricate market data or financial results, including demo/placeholder numbers presented as real.
- Always label USD vs UAH and gross vs net vs hypothetical tax.
- Keep percentages and monetary amounts distinct; never mix units.
- Respect the approved conventions: capital entered in UAH, converted at the official NBU rate on the initial valuation date; monthly rebalance on the first XNYS session after close, effective next session; hypothetical 23% default tax on positive UAH appreciation vs original UAH capital, never deducted from holdings.

D. BACKEND SEPARATION
- The authoritative financial engine is a separate Python 3.11+ FastAPI service (pandas, NumPy, yfinance, PyArrow, pytest), developed and deployed outside Lovable.
- Frontend talks to it only through the documented versioned REST API.
- Do not replace Python functionality with JavaScript, server functions, Edge Functions or a database.
- Do not assume Lovable hosting runs the Python service.
- Never put provider credentials or secrets in frontend code.

E. DATA INTEGRITY
- USD/UAH comes only from official NBU rates.
- XNYS is the valuation calendar; BTC uses completed UTC daily candles.
- No backward filling; no future observations in historical calculations.
- Show stale, incomplete or unavailable data explicitly with timestamps and backend diagnostics.
- Never silently substitute invented values; null metrics display as "unavailable" with the reason.

F. USER EXPERIENCE
- Interface language: Ukrainian. Code, identifiers and API fields: English.
- Look: professional financial analytics terminal; dense, clear, no decorative clutter.
- All important screens work on desktop and smaller screens.
- Every data view has loading, empty, error and stale-data states.

G. TESTING
- Verify the functionality implemented in each stage.
- Never claim tests passed unless they were executed in this stage.
- Never mark incomplete features as complete.
- Preserve existing working functionality.

H. COMMUNICATION
- Explain major changes clearly; report assumptions and blockers.
- Never silently change architectural or financial decisions; document any inconsistency and its impact.
- Ask for clarification only when an unresolved decision materially affects implementation.
```
